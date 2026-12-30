`timescale 1 ps/1 ps

// Clock: posedge at 5,15,25,...  negedge at 10,20,...
// data / data_valid change only right after a negedge. match is compared 1 ps before every clock edge.
// Reset type of the state register is not specified -> every reset is held across >= 2 posedges and
// released at a negedge (async and sync designs converge). match itself is specified to be 0 whenever
// rst_n = 0, so it is compared during reset too (also right after an off-edge assertion), except before
// the first posedge of the very first reset (state may still be X there in a sync-reset design).
module tb();
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst_n, data, data_valid;
    wire  match_ref, match_dut;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .data(data), .data_valid(data_valid), .match(match_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .data(data), .data_valid(data_valid), .match(match_dut));

    int errors = 0, samples = 0, errortime = 0;
    int err_m = 0, errt_m = 0;
    int n_match = 0;
    logic chk_en = 1'b0;
    int gap_pct = 30;          // probability (%) of invalid cycles before each valid bit
    integer seed = 31337;

    task automatic check();
        if (chk_en) begin
            samples++;
            if (match_ref === 1'b1) n_match++;
            if (match_ref !== match_dut) begin
                if (errors == 0) errortime = $time;
                errors++;
                if (err_m == 0) errt_m = $time;
                err_m++;
            end
        end
    endtask

    initial begin
        #4;
        forever begin check(); #5; end
    end

    // one clock cycle of input (called right after a negedge)
    task automatic cyc(input logic v, input logic d);
        data_valid = v;
        data = d;
        @(negedge clk);
    endtask

    task automatic invalid(input int n);
        for (int i = 0; i < n; i++) cyc(1'b0, $urandom_range(0, 1));
    endtask

    // a valid bit, possibly preceded by random invalid cycles
    task automatic vbit(input logic b);
        while ($urandom_range(0, 99) < gap_pct) invalid($urandom_range(1, 3));
        cyc(1'b1, b);
    endtask

    task automatic vbits(input logic [31:0] v, input int n);
        for (int i = n - 1; i >= 0; i--) vbit(v[i]);
    endtask

    task automatic vrand(input int n);
        for (int i = 0; i < n; i++) vbit($urandom_range(0, 1));
    endtask

    // valid bits without gaps
    task automatic tight(input logic [31:0] v, input int n);
        for (int i = n - 1; i >= 0; i--) cyc(1'b1, v[i]);
    endtask

    task automatic reset_hold();
        data_valid = 1'b0; data = 1'b0;
        @(negedge clk); @(negedge clk); @(negedge clk);
        rst_n = 1'b1;
    endtask

    initial begin
        void'($urandom(seed));
        data = 1'b0; data_valid = 1'b0;
        rst_n = 1'b0;
        @(posedge clk); #1 chk_en = 1'b1;
        @(negedge clk); @(negedge clk);
        rst_n = 1'b1;

        // ---- directed, no gaps
        tight(4'b0110, 4); tight(4'b1111, 4);
        tight(8'b0110_0110, 8);                // back to back: two detections
        tight(7'b0110_110, 7); tight(4'b1111, 4);  // would overlap: only one detection
        tight(9'b0_0110_0110, 9);
        tight(11'b00_0110_1_0110, 11);
        tight(12'b0110_0110_0110, 12);
        tight(6'b011110, 6); tight(5'b01010, 5); tight(6'b001100, 6);
        tight(7'b0110111, 7);
        tight(10'b0111_0110_11, 10);
        // invalid cycle exactly in the accept cycle: detection restarts from scratch
        tight(4'b0110, 4); invalid(1); tight(3'b110, 3); tight(4'b1111, 4);
        tight(4'b0110, 4); invalid(1); tight(4'b0110, 4);
        tight(4'b0110, 4); invalid(3); tight(4'b0110, 4); cyc(1'b1, 1'b1);
        tight(4'b0110, 4); invalid(1); tight(1'b0, 1); tight(3'b110, 3); tight(2'b11, 2);
        // gaps inside the sequence (bits held across invalid cycles)
        tight(1'b0, 1); invalid(2); tight(1'b1, 1); invalid(1); tight(1'b1, 1); invalid(4); tight(1'b0, 1); tight(2'b11, 2);
        tight(3'b011, 3); invalid(1); tight(1'b0, 1); invalid(2); tight(4'b0110, 4); tight(1'b1, 1);
        tight(3'b011, 3); invalid(1); tight(1'b1, 1); tight(1'b0, 1); tight(2'b11, 2);
        // invalid cycles with constant data patterns that would form 0110 if not ignored
        tight(1'b1, 1);
        for (int k = 0; k < 4; k++) cyc(1'b0, k == 1 || k == 2);
        tight(2'b11, 2);
        tight(2'b01, 2); cyc(1'b0, 1'b1); cyc(1'b0, 1'b0); tight(2'b11, 2);
        // long invalid stretch inside a sequence
        tight(3'b011, 3); invalid(20); tight(1'b0, 1); tight(1'b1, 1);

        // ---- randomised: injected sequences with random gaps + random bits
        for (int it = 0; it < 400; it++) begin
            gap_pct = $urandom_range(0, 3) * 15;
            case ($urandom_range(0, 7))
                0, 1:    vbits(4'b0110, 4);
                2:       vbits(8'b0110_0110, 8);
                3:       vbits(7'b0110_110, 7);
                4:       begin vbits(4'b0110, 4); invalid($urandom_range(1, 2)); end
                default: vrand($urandom_range(1, 8));
            endcase
        end
        // fully random valid / data
        for (int i = 0; i < 600; i++) cyc($urandom_range(0, 3) != 0, $urandom_range(0, 1));

        // ---- reset asserted between clock edges while match is high (match must drop at once)
        for (int k = 0; k < 4; k++) begin
            tight(3'b111, 3);                  // state is now IDLE whatever it was
            gap_pct = 25 * k;
            vbits(3'b011, 3);
            data_valid = 1'b1; data = 1'b0;
            @(posedge clk); #(2 + k % 2) rst_n = 1'b0;
            reset_hold();
            vrand(2 * k + 1);
        end
        // reset while 011 has been seen: state must be back to IDLE afterwards ("0" would complete 0110)
        tight(3'b111, 3); tight(3'b011, 3);
        data_valid = 1'b0; data = 1'b0;
        @(posedge clk); #3 rst_n = 1'b0;
        reset_hold();
        tight(1'b0, 1); tight(4'b1110, 4); tight(4'b0110, 4); tight(1'b1, 1);
        // reset in a cycle where data_valid is low and match is high (asserted just before a posedge)
        tight(3'b111, 3); tight(4'b0110, 4);
        data_valid = 1'b0; data = 1'b0;
        #2 rst_n = 1'b0;
        reset_hold();
        vrand(20);

        for (int it = 0; it < 200; it++) begin
            gap_pct = $urandom_range(0, 3) * 15;
            if ($urandom_range(0, 2) == 0) vbits(4'b0110, 4);
            else if ($urandom_range(0, 3) == 0) begin vbits(4'b0110, 4); invalid(1); end
            else vrand($urandom_range(1, 6));
        end
        cyc(1'b0, 1'b0); cyc(1'b0, 1'b0);
        #1 $finish;
    end

    final begin
        if (err_m) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "match", err_m, errt_m);
        else $display("Hint: Output '%s' has no mismatches.", "match");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #10000000;
        $display("TIMEOUT");
        $finish();
    end
endmodule
