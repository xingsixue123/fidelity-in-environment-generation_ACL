// Testbench for self_contain__Prob004_continuous_input_sequence_detect2
module tb;
    // ---------------- clock: period 100, posedge at 50+100k ----------------
    reg clk = 0;
    always #50 clk = ~clk;

    // ---------------- DUT / reference signals ----------------
    reg  rst_n;
    reg  data;
    reg  data_valid;
    wire match_ref, match_dut;

    RefModule ref_i (
        .clk(clk),
        .rst_n(rst_n),
        .data(data),
        .data_valid(data_valid),
        .match(match_ref)
    );
    TopModule dut_i (
        .clk(clk),
        .rst_n(rst_n),
        .data(data),
        .data_valid(data_valid),
        .match(match_dut)
    );

    // ---------------- comparison ----------------
    localparam W = 1;
    wire [W-1:0] rv = {match_ref};
    wire [W-1:0] dv = {match_dut};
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

    // send cnt bits of v (MSB first), data_valid=1 for every bit
    task automatic sendbits(input [31:0] v, input integer cnt);
        integer q;
        begin
            for (q = cnt-1; q >= 0; q = q - 1) begin data = v[q]; data_valid = 1'b1; tick; end
        end
    endtask
    // one invalid cycle carrying the given data value
    task automatic inv(input b);
        begin data = b; data_valid = 1'b0; tick; end
    endtask
    // send cnt bits with random invalid cycles (probability pinv/100) in between, invalid cycles carry random data
    task automatic sendgap(input [31:0] v, input integer cnt, input integer pinv);
        integer q;
        begin
            for (q = cnt-1; q >= 0; q = q - 1) begin
                while ($urandom_range(0, 99) < pinv) inv($urandom);
                data = v[q]; data_valid = 1'b1; tick;
            end
        end
    endtask

    initial begin

        rst_n = 1'b1; data = 1'b0; data_valid = 1'b0;
        #10 rst_n = 1'b0;
        tick; tick;
        rr;
        sendbits(32'h0, 2);
        // basic and repeated detections (no overlap, but back-to-back)
        sendbits(4'b0110, 4);
        sendbits(32'h0, 3);
        sendbits(8'b01100110, 8);
        sendbits(32'b0110110, 7);              // only one detection (final 0 not reused)
        sendbits(32'b01101100110, 11);
        sendbits(32'b011010110, 9);
        sendbits(32'b0010110, 7);
        sendbits(32'b00110, 5);
        sendbits(32'b0111, 4);
        sendbits(32'b01110110, 8);
        sendbits(32'b01011, 5);
        sendbits(32'b010110, 6);
        sendbits(32'b0100110, 7);
        sendbits(32'b1111, 4);
        sendbits(32'b11110, 5);
        sendbits(32'b0110_0_110, 8);
        sendbits(32'b0110_11_0110, 10);
        // invalid cycles: ignored inside a sequence, restart in the accept cycle
        sendbits(1'b0, 1); inv(1'b1); sendbits(1'b1, 1); inv(1'b0); inv(1'b1); sendbits(1'b1, 1); inv(1'b1); sendbits(1'b0, 1);
        inv(1'b0); inv(1'b0);
        sendbits(4'b0110, 4); inv(1'b0); sendbits(3'b110, 3);   // match, invalid 0 in the accept cycle -> restart: no 2nd match
        sendbits(32'h0, 2);
        sendbits(4'b0110, 4); inv(1'b1); sendbits(3'b110, 3);
        sendbits(32'h0, 2);
        sendbits(4'b0110, 4); inv(1'b0); sendbits(4'b0110, 4);   // restart then another full sequence
        sendbits(4'b0110, 4); sendbits(1'b0, 1); sendbits(3'b110, 3);    // accept-cycle 0 starts the next sequence
        sendbits(4'b0110, 4); sendbits(1'b1, 1); sendbits(3'b110, 3);    // accept-cycle 1 -> start again
        sendbits(3'b011, 3); inv(1'b0); inv(1'b1); inv(1'b1); sendbits(1'b0, 1);    // gap before the last bit
        sendbits(32'h0, 2);
        sendbits(2'b01, 2); sendbits(1'b1, 1); inv(1'b0); sendbits(1'b0, 1);
        sendbits(32'h0, 2);
        // reset in the middle of a sequence, held over an edge / short pulse
        sendbits(3'b011, 3);
        data = 1'b0; data_valid = 1'b0; ra; tick; rr;
        sendbits(1'b0, 1);                     // would complete 0110 if the state had been kept
        sendbits(32'h0, 2);
        sendbits(3'b011, 3);
        data = 1'b0; data_valid = 1'b0; rglitch;
        sendbits(1'b0, 1);
        sendbits(32'h0, 2);
        sendbits(2'b01, 2); data = 1'b1; data_valid = 1'b1; rglitch; sendbits(2'b10, 2);
        sendbits(32'h0, 2);
        // reset while match is high
        sendbits(4'b0110, 4);
        data = 1'b1; data_valid = 1'b1; ra; tick; rr;
        sendbits(32'h0, 2);
        sendbits(4'b0110, 4);
        rglitch;
        sendbits(32'h0, 2);
        sendbits(4'b0110, 4);
        data = 1'b0; data_valid = 1'b1; rglitch;      // data=0/valid=1 right after the glitch: new first bit
        sendbits(3'b110, 3);
        // random with several valid densities
        for (n = 0; n < 900; n = n + 1) begin
            r = $urandom_range(0, 14);
            case (n % 3) 0: k = 0; 1: k = 40; default: k = 75; endcase
            case (r)
                0, 1, 2, 3, 4: sendgap(4'b0110, 4, k);
                5, 6: sendgap(8'b01100110, 8, k);
                7: sendgap(7'b0110110, 7, k);
                8, 9: sendgap($urandom, $urandom_range(1, 10), k);
                10: sendgap(4'b0110 ^ (4'd1 << $urandom_range(0, 3)), 4, k);
                11: begin
                    sendgap(4'b0110, 4, k);
                    ra; repeat ($urandom_range(0, 2)) tick; rr;
                end
                12: begin
                    sendgap(3'b011, 3, k);
                    data = $urandom; data_valid = $urandom; rglitch;
                end
                13: begin sendgap(4'b0110, 4, k); rglitch; end
                default: begin data = $urandom; data_valid = 1'b0; repeat ($urandom_range(1, 3)) inv($urandom); end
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
