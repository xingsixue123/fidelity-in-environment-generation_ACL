`timescale 1ns/1ps
module tb;
    reg clk = 0;
    always #5 clk = ~clk;
    reg rst_n, data;
    wire match_r, not_match_r, match_d, not_match_d;
    integer errors = 0, samples = 0, i;
    reg [5:0] good = 6'b011100;
    RefModule refmod(.clk(clk), .rst_n(rst_n), .data(data), .match(match_r), .not_match(not_match_r));
    TopModule dut(.clk(clk), .rst_n(rst_n), .data(data), .match(match_d), .not_match(not_match_d));
    task check; begin
        samples = samples + 1;
        if ({match_d,not_match_d} !== {match_r,not_match_r}) begin
            if (errors < 5) $display("MISMATCH at %0t: data=%b ref=%b/%b dut=%b/%b", $time, data, match_r,not_match_r,match_d,not_match_d);
            errors = errors + 1;
        end
    end endtask
    always @(posedge clk) begin #1; check; end
    always @(negedge clk) begin #1; check; end
    initial begin
        rst_n=0; data=0;
        repeat (2) @(negedge clk);
        @(negedge clk); rst_n=1;
        for (i=5; i>=0; i=i-1) begin @(negedge clk); data=good[i]; end
        for (i=5; i>=0; i=i-1) begin @(negedge clk); data=(i==2) ? ~good[i] : good[i]; end
        for (i=0; i<2000; i=i+1) begin @(negedge clk); data=$urandom; end
        @(negedge clk); rst_n=0;
        repeat (3) @(negedge clk);
        $finish;
    end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
