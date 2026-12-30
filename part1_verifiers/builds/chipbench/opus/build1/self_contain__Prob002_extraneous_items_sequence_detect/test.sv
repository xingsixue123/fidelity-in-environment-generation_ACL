`timescale 1 ps/1 ps

module tb();
    reg clk = 1'b0;
    initial forever #5 clk = ~clk;

    logic rst_n;
    logic a;
    wire  match_ref;
    wire  match_dut;

    reg chk_en = 1'b1;   // sampling enable (stimulus may clear it, e.g. while an unspecified-type reset is active)
    integer errors = 0, samples = 0;
    integer err_match = 0, errt_match = 0;

    RefModule  good1 (
        .clk(clk),
        .rst_n(rst_n),
        .a(a),
        .match(match_ref) );

    TopModule  top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .a(a),
        .match(match_dut) );

    task automatic tb_sample;
        bit bad;
        bad = 1'b0;
        if (chk_en) begin
            samples = samples + 1;
            if (match_ref !== (match_ref ^ match_dut ^ match_ref)) begin   // reference X bits = don't care
                if (err_match == 0) errt_match = $time;
                err_match = err_match + 1;
                bad = 1'b1;
            end
            if (bad) errors = errors + 1;
        end
    endtask

    always @(posedge clk) begin #2 tb_sample; end
    always @(negedge clk) begin #2 tb_sample; end

    task automatic tb_reset_pulse(input integer ncyc);
        @(posedge clk); #3 rst_n = 1'b0;
        repeat (ncyc) @(negedge clk);
        rst_n = 1'b1;
    endtask
    task automatic send(input [31:0] bits, input integer n);
        integer j;
        for (j = n - 1; j >= 0; j = j - 1) begin @(negedge clk); a = bits[j]; end
    endtask
    // after a reset release the first received bit is forced to 0, so that the 8-bit window
    // right after reset can never look like "11xxx110" preceded by a reset value
    task automatic release_reset;
        @(negedge clk); rst_n = 1'b1; a = 1'b0;
    endtask

    initial begin : stimulus

        integer k;
        rst_n = 1'b0; a = 1'b0;
        repeat (3) @(negedge clk);
        release_reset;
        send(9'b011_000_110, 9); send(9'b011_111_110, 9); send(9'b011_101_110, 9);
        send(12'b011_010_110_110, 12);           // two detections sharing bits? (only one 011..110 window)
        send(15'b011_011_110_110_110, 15);       // overlapping occurrences
        send(9'b111_000_110, 9); send(9'b011_000_111, 9);
        for (k = 0; k < 1500; k = k + 1) begin
            case ($urandom % 5)
                0: send({3'b011, 3'($urandom), 3'b110}, 9);
                1: send({3'b011, 3'($urandom)}, 6);
                2: send(3'b110, 3);
                default: send($urandom, 1 + $urandom % 4);
            endcase
            if (k % 300 == 299) begin
                @(posedge clk); #3 rst_n = 1'b0;
                repeat (1 + $urandom % 3) @(negedge clk);
                release_reset;
            end
        end
        // reset while match is high
        send(9'b011_000_110, 9); @(negedge clk); a = 0; @(posedge clk); #2 rst_n = 1'b0;
        repeat (2) @(negedge clk); release_reset;
        send(9'b011_000_110, 9); send(0, 4);
        #1 $finish;
    end

    final begin
        if (err_match) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "match", err_match, errt_match);
        else $display("Hint: Output '%s' has no mismatches.", "match");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #2000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
