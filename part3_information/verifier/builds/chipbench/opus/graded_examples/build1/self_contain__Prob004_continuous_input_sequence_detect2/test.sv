`timescale 1 ps/1 ps

module stimulus_gen (
    input  clk,
    output logic rst_n,
    output logic data,
    output logic data_valid
);
    // one valid bit
    task vbit(input bit b);
        @(posedge clk) begin data <= b; data_valid <= 1'b1; end
    endtask

    // n invalid cycles with random (ignored) data
    task gap(input int n);
        repeat (n) @(posedge clk) begin data <= $urandom; data_valid <= 1'b0; end
    endtask

    // n low bits of v as valid bits, MSB first
    task vseq(input [31:0] v, input int n);
        for (int i = n - 1; i >= 0; i--) vbit(v[i]);
    endtask

    // n low bits of v, MSB first, with random invalid gaps between the bits
    task vseq_gaps(input [31:0] v, input int n);
        for (int i = n - 1; i >= 0; i--) begin
            vbit(v[i]);
            if (i != 0 && $urandom % 2) gap(1 + $urandom % 3);
        end
    endtask

    // reset asserted at a clock edge and held over n rising edges
    task reset_cycles(input int n);
        @(posedge clk) begin rst_n <= 1'b0; data <= $urandom; data_valid <= $urandom; end
        repeat (n - 1) @(posedge clk) begin data <= $urandom; data_valid <= $urandom; end
        @(posedge clk) begin rst_n <= 1'b1; data <= $urandom; data_valid <= $urandom; end
    endtask

    initial begin
        rst_n <= 1'b0; data <= 1'b0; data_valid <= 1'b0;
        @(posedge clk) begin data <= 1'b1; data_valid <= 1'b1; end
        @(posedge clk) begin data <= 1'b0; data_valid <= 1'b1; end
        @(posedge clk) begin rst_n <= 1'b1; data <= 1'b1; data_valid <= 1'b0; end

        gap(2);
        // plain detection, then back-to-back (second 0110 directly after acceptance)
        vseq(4'b0110, 4); gap(2);
        vseq(8'b0110_0110, 8); gap(2);
        vseq(12'b0110_0110_0110, 12); gap(2);
        // non-overlap: the accepting 0 is not reused ("0110110" detects once)
        vseq(7'b0110110, 7); gap(2);
        vseq(10'b0110110110, 10); gap(2);
        // invalid cycles inside the sequence are ignored (with ignored data both 0 and 1)
        vbit(0); gap(1); vbit(1); gap(2); vbit(1); gap(1); vbit(0); gap(3);
        vbit(0); @(posedge clk) begin data <= 1'b0; data_valid <= 1'b0; end
        vbit(1); @(posedge clk) begin data <= 1'b0; data_valid <= 1'b0; end
        vbit(1); @(posedge clk) begin data <= 1'b1; data_valid <= 1'b0; end
        vbit(0); gap(2);
        // invalid in the accept cycle: restart from scratch
        vseq(4'b0110, 4); gap(1); vseq(3'b110, 3); gap(2);
        vseq(4'b0110, 4); gap(1); vseq(4'b0110, 4); gap(2);
        vseq(4'b0110, 4); @(posedge clk) begin data <= 1'b0; data_valid <= 1'b0; end
        vseq(3'b110, 3); gap(2);
        // valid 1 in the accept cycle
        vseq(5'b01101, 5); vseq(4'b0110, 4);
        // failure fall-backs of every state
        vseq(5'b00110, 5); gap(1);
        vseq(6'b010110, 6); gap(1);
        vseq(7'b0110110, 7); gap(1);
        vseq(8'b01110110, 8); gap(1);
        vseq(8'b01100110, 8); gap(1);
        vseq(9'b011010110, 9); gap(1);
        vseq(8'b11110110, 8); gap(1);
        vseq(8'b00000000, 8); vseq(8'b11111111, 8);
        // all 8-bit valid sequences
        for (int v = 0; v < 256; v++) vseq(v, 8);
        gap(3);
        // reset in the middle of a sequence, and while match is high
        vseq(3'b011, 3); reset_cycles(2); vseq(1'b0, 1); vseq(4'b0110, 4); gap(1);
        vseq(4'b0110, 4); reset_cycles(1); vseq(3'b110, 3); gap(2);
        vseq(3'b011, 3);
        @(posedge clk) begin rst_n <= 1'b0; data <= 1'b0; data_valid <= 1'b1; end
        @(posedge clk) begin rst_n <= 1'b1; data <= 1'b1; data_valid <= 1'b1; end
        vseq(3'b110, 3); gap(1);
        vseq(4'b0110, 4); gap(1); // detection after the reset

        // random section: biased toward 0110 with random valid gaps
        for (int n = 0; n < 1500; n++) begin
            case ($urandom % 10)
                0, 1, 2: vseq_gaps(4'b0110, 4);
                3:       vseq_gaps($urandom, 4);
                4:       vseq_gaps({3'b011, 3'b011, 1'b0}, 7);
                5:       if ($urandom % 12 == 0) reset_cycles(1 + $urandom % 2); else gap(1);
                default: @(posedge clk) begin data <= ($urandom % 3 == 0); data_valid <= ($urandom % 4 != 0); end
            endcase
        end
        gap(3);

        @(posedge clk);
        #1 $finish;
    end
endmodule

module tb();
    typedef struct packed {
        int errors;
        int errortime;
        int errors_match;
        int errortime_match;
        int clocks;
    } stats;
    stats stats1;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst_n, data, data_valid;
    logic match_ref, match_dut;

    stimulus_gen stim1 (.clk, .rst_n, .data, .data_valid);
    RefModule good1 (.clk(clk), .rst_n(rst_n), .data(data), .data_valid(data_valid), .match(match_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .data(data), .data_valid(data_valid), .match(match_dut));

    // X/Z in the reference output means "don't care"; X/Z in the DUT output
    // where the reference is known is a mismatch.
    wire tb_match = ( { match_ref } === ( { match_ref } ^ { match_dut } ^ { match_ref } ) );

    // Sample 1 time unit before every clock edge (all signals settled).
    always begin
        #4;
        stats1.clocks++;
        if (!tb_match) begin
            if (stats1.errors == 0) stats1.errortime = $time;
            stats1.errors++;
        end
        if (match_ref !== (match_ref ^ match_dut ^ match_ref)) begin
            if (stats1.errors_match == 0) stats1.errortime_match = $time;
            stats1.errors_match++;
        end
        #1;
    end

    final begin
        if (stats1.errors_match) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "match", stats1.errors_match, stats1.errortime_match);
        else $display("Hint: Output '%s' has no mismatches.", "match");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", stats1.errors, stats1.clocks);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", stats1.errors, stats1.clocks);
    end

    initial begin
        #2000000
        $display("TIMEOUT");
        $finish();
    end
endmodule
