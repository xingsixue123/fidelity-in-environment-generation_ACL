`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n, a;
    wire match_r, match_d;
    integer errors=0, samples=0, i;
    RefModule refmod(.clk(clk),.rst_n(rst_n),.a(a),.match(match_r));
    TopModule dut(.clk(clk),.rst_n(rst_n),.a(a),.match(match_d));
    task check; begin
        samples=samples+1;
        if(match_d!==match_r) begin
            if(errors<5) $display("MISMATCH at %0t: a=%b ref=%b dut=%b",$time,a,match_r,match_d);
            errors=errors+1;
        end
    end endtask
    always @(posedge clk) begin #1; check; end
    initial begin
        rst_n=0; a=0;
        repeat(2) @(negedge clk);
        @(negedge clk); rst_n=1;
        // 011XXX110 with several choices for the middle bits.
        for(i=0;i<3;i=i+1) begin
            @(negedge clk); a=0; @(negedge clk); a=1; @(negedge clk); a=1;
            @(negedge clk); a=i[0]; @(negedge clk); a=i[1]; @(negedge clk); a=i[0]^i[1];
            @(negedge clk); a=1; @(negedge clk); a=1; @(negedge clk); a=0;
            repeat(4) @(negedge clk);
        end
        for(i=0;i<3000;i=i+1) begin @(negedge clk); a=$urandom; end
        @(negedge clk); rst_n=0;
        repeat(3) @(negedge clk);
        $finish;
    end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
