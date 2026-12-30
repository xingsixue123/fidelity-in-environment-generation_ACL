// Testbench for self_contain__Prob007_data_accumulation_output
module tb;
    // ---------------- clock: period 100, posedge at 50+100k ----------------
    reg clk = 0;
    always #50 clk = ~clk;

    // ---------------- DUT / reference signals ----------------
    reg  rst_n;
    reg  [7:0] data_in;
    reg  valid_a;
    reg  ready_b;
    wire ready_a_ref, ready_a_dut;
    wire valid_b_ref, valid_b_dut;
    wire [9:0] data_out_ref, data_out_dut;

    RefModule ref_i (
        .clk(clk),
        .rst_n(rst_n),
        .data_in(data_in),
        .valid_a(valid_a),
        .ready_b(ready_b),
        .ready_a(ready_a_ref),
        .valid_b(valid_b_ref),
        .data_out(data_out_ref)
    );
    TopModule dut_i (
        .clk(clk),
        .rst_n(rst_n),
        .data_in(data_in),
        .valid_a(valid_a),
        .ready_b(ready_b),
        .ready_a(ready_a_dut),
        .valid_b(valid_b_dut),
        .data_out(data_out_dut)
    );

    // ---------------- comparison ----------------
    localparam W = 12;
    wire [W-1:0] rv = {ready_a_ref, valid_b_ref, data_out_ref};
    wire [W-1:0] dv = {ready_a_dut, valid_b_dut, data_out_dut};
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

    // one cycle with given handshake inputs, data biased to extremes
    task automatic cyc(input va, input rb);
        begin
            valid_a = va; ready_b = rb;
            case ($urandom_range(0, 7))
                0: data_in = 8'hFF;
                1: data_in = 8'h00;
                default: data_in = $urandom;
            endcase
            tick;
        end
    endtask
    // cycles with valid_a prob pa %, ready_b prob pb %
    task automatic phase(input integer cycles, input integer pa, input integer pb);
        integer q;
        begin
            for (q = 0; q < cycles; q = q + 1)
                cyc($urandom_range(0, 99) < pa, $urandom_range(0, 99) < pb);
        end
    endtask

    initial begin

        rst_n = 1'b1; valid_a = 1'b0; ready_b = 1'b0; data_in = 8'h00;
        #10 rst_n = 1'b0;
        tick; tick;
        valid_a = 1'b1; ready_b = 1'b1; data_in = 8'hFF;   // handshake inputs active during reset: nothing may happen
        tick;
        rr;
        // full speed, downstream always ready: no bubbles
        phase(40, 100, 100);
        // maximum values
        for (i = 0; i < 12; i = i + 1) begin data_in = 8'hFF; valid_a = 1'b1; ready_b = 1'b1; tick; end
        // downstream stalls: ready_b low
        phase(20, 100, 0);
        phase(3, 100, 0);
        phase(1, 100, 100);
        phase(10, 100, 0);
        cyc(1'b1, 1'b1); cyc(1'b1, 1'b1); cyc(1'b0, 1'b1); cyc(1'b1, 1'b0); cyc(1'b1, 1'b1);
        // sparse upstream
        phase(60, 25, 100);
        phase(60, 25, 30);
        phase(60, 60, 60);
        phase(60, 90, 90);
        phase(60, 100, 10);
        phase(60, 100, 50);
        // asynchronous reset in the middle of a group (held, and short pulse between edges)
        phase(7, 100, 100);
        ra; phase(2, 100, 100); rr; phase(30, 100, 100);
        phase(6, 100, 100);
        rglitch; phase(30, 100, 100);
        phase(4, 100, 0);                  // valid_b high and stalled ...
        rglitch;                           // ... reset clears valid_b, data_out
        phase(25, 80, 80);
        phase(4, 100, 0);
        ra; tick; rr;
        phase(25, 80, 80);
        // random traffic with varying densities and resets
        for (n = 0; n < 150; n = n + 1) begin
            case ($urandom_range(0, 6))
                0: phase($urandom_range(5, 40), 100, 100);
                1: phase($urandom_range(5, 40), 100, 0);
                2: phase($urandom_range(5, 40), 50, 50);
                3: phase($urandom_range(5, 40), 90, 20);
                4: phase($urandom_range(5, 40), 20, 90);
                5: begin
                    phase($urandom_range(1, 20), $urandom_range(30, 100), $urandom_range(0, 100));
                    valid_a = $urandom; ready_b = $urandom;
                    if ($urandom_range(0, 1)) begin ra; repeat ($urandom_range(0, 2)) tick; rr; end
                    else rglitch;
                end
                default: phase($urandom_range(1, 12), $urandom_range(0, 100), $urandom_range(0, 100));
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
