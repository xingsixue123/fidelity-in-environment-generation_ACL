// Testbench for self_contain__Prob006_data_serial-to-parallel_circuit
module tb;
    // ---------------- clock: period 100, posedge at 50+100k ----------------
    reg clk = 0;
    always #50 clk = ~clk;

    // ---------------- DUT / reference signals ----------------
    reg  rst_n;
    reg  valid_a;
    reg  data_a;
    wire ready_a_ref, ready_a_dut;
    wire valid_b_ref, valid_b_dut;
    wire [5:0] data_b_ref, data_b_dut;

    RefModule ref_i (
        .clk(clk),
        .rst_n(rst_n),
        .valid_a(valid_a),
        .data_a(data_a),
        .ready_a(ready_a_ref),
        .valid_b(valid_b_ref),
        .data_b(data_b_ref)
    );
    TopModule dut_i (
        .clk(clk),
        .rst_n(rst_n),
        .valid_a(valid_a),
        .data_a(data_a),
        .ready_a(ready_a_dut),
        .valid_b(valid_b_dut),
        .data_b(data_b_dut)
    );

    // ---------------- comparison ----------------
    localparam W = 8;
    wire [W-1:0] rv = {ready_a_ref, valid_b_ref, data_b_ref};
    wire [W-1:0] dv = {ready_a_dut, valid_b_dut, data_b_dut};
    integer errors  = 0;
    integer samples = 0;

    // bit i is checked when care[i]=1 and the reference bit is not X (an X in the reference matches anything);
    // a Z in the reference must be matched by Z.
    function automatic bit differs(input [W-1:0] r, input [W-1:0] d, input [W-1:0] care);
        integer i;
        begin
            differs = 0;
            for (i = 0; i < W; i = i + 1)
                if (care[i] && r[i] !== 1'bx && r[i] !== d[i]) differs = 1;
        end
    endfunction

    task automatic check;
        begin
            samples = samples + 1;
            if (differs(rv, dv, {W{1'b1}})) begin
                errors = errors + 1;
                if (errors <= 10)
                    $display("MISMATCH t=%0t ref=%h dut=%h", $time, rv, dv);
            end
        end
    endtask

    // Sampling points per clock cycle (posedge at 50+100k): posedge+20, negedge+20, next posedge-10.
    initial begin
        #40 check;                       // just before the first posedge
        forever begin
            #30 check;                   // posedge + 20
            #50 check;                   // negedge + 20
            #20 check;                   // next posedge - 10
        end
    end

    // ---------------- stimulus helpers (inputs change 10 after posedge) ----------------
    task automatic tick;                 // advance to the next posedge + 10
        begin
            @(posedge clk);
            #10;
        end
    endtask
    task automatic ra;                   // call at posedge+10: assert reset asynchronously at posedge+40
        begin #30; rst_n = 1'b0; end
    endtask
    task automatic rr;                   // call at posedge+10: release reset at posedge+40
        begin #30; rst_n = 1'b1; end
    endtask
    task automatic rglitch;              // call at posedge+10: reset low from posedge+40 to posedge+80 (no clock edge inside)
        begin #30; rst_n = 1'b0; #40; rst_n = 1'b1; end
    endtask

    integer i, j, k, n, r;
    reg [127:0] tmp;

    // send cnt bits (LSB of v first), valid_a=1 each cycle
    task automatic sendw(input [31:0] v, input integer cnt);
        integer q;
        begin
            for (q = 0; q < cnt; q = q + 1) begin data_a = v[q]; valid_a = 1'b1; tick; end
        end
    endtask
    task automatic idle(input integer cycles);
        begin valid_a = 1'b0; data_a = $urandom; repeat (cycles) tick; end
    endtask
    // cnt bits with random gaps (prob pg %), gap cycles carry random data_a
    task automatic sendgap(input integer cnt, input integer pg);
        integer q;
        begin
            for (q = 0; q < cnt; q = q + 1) begin
                while ($urandom_range(0, 99) < pg) begin valid_a = 1'b0; data_a = $urandom; tick; end
                valid_a = 1'b1; data_a = $urandom; tick;
            end
        end
    endtask

    initial begin

        rst_n = 1'b1; valid_a = 1'b1; data_a = 1'b1;
        #10 rst_n = 1'b0;
        tick; tick;
        data_a = 1'b1; valid_a = 1'b1;     // bits presented during reset are ignored
        tick;
        rr;
        // valid bits already at the first edge after release (ready_a still 0): not received
        sendw(32'b101101, 6);               // first bit (1) is dropped, then five of the next word...
        sendw(32'b000000, 6);
        sendw(32'b111111, 6);
        sendw(32'b100000, 6);
        sendw(32'b000001, 6);
        sendw(32'b010101, 6);
        sendw(32'b101010, 6);
        idle(3);
        // words with gaps
        sendw(32'b011, 3); idle(2); sendw(32'b101, 3);
        idle(1);
        sendw(32'b1, 1); idle(1); sendw(32'b0, 1); idle(2); sendw(32'b1, 1); idle(1); sendw(32'b1, 1); idle(1); sendw(32'b0, 1); idle(1); sendw(32'b1, 1);
        idle(4);
        // partial word, then reset held over clock edges: partial word discarded; ready_a restarts
        sendw(32'b10110, 5);
        valid_a = 1'b1; data_a = 1'b1; ra; tick; tick; rr;
        sendw(32'b111111, 8);               // 1st bit dropped (ready_a low), rest form words
        idle(2);
        // partial word, short async reset pulse
        sendw(32'b01101, 4);
        valid_a = 1'b0; rglitch;
        sendw(32'b110011, 7);
        idle(2);
        sendw(32'b10, 2);
        valid_a = 1'b1; data_a = 1'b1; rglitch;
        sendw(32'b110011, 7);
        idle(3);
        // reset while valid_b is high (outputs cleared asynchronously)
        sendw(32'b100110, 6);
        valid_a = 1'b0; ra; tick; rr; idle(3);
        sendw(32'b111000, 7);
        valid_a = 1'b0; rglitch; idle(2);
        sendw(32'b001100, 7);
        sendw(32'b001100, 6);
        // random
        for (n = 0; n < 500; n = n + 1) begin
            r = $urandom_range(0, 9);
            case (r)
                0, 1, 2: sendgap(6, 0);
                3, 4: sendgap(12, 0);
                5: sendgap($urandom_range(1, 14), 50);
                6: sendgap($urandom_range(1, 14), 20);
                7: begin
                    sendgap($urandom_range(1, 11), 20);
                    valid_a = $urandom; data_a = $urandom; ra; repeat ($urandom_range(0, 2)) tick; rr;
                end
                8: begin
                    sendgap($urandom_range(1, 11), 20);
                    valid_a = $urandom; data_a = $urandom; rglitch;
                end
                default: begin valid_a = 1'b0; data_a = $urandom; repeat ($urandom_range(1, 4)) tick; end
            endcase
        end

        tick; tick; tick;
        $finish;
    end

    final begin
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    // watchdog (never reached in a normal run)
    initial begin
        #50000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
