`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n, data, data_valid;
    wire match_r, match_d;
    integer errors=0, samples=0, i;
    reg [3:0] pat = 4'b0110;
    RefModule refmod(.clk(clk),.rst_n(rst_n),.data(data),.data_valid(data_valid),.match(match_r));
    TopModule dut(.clk(clk),.rst_n(rst_n),.data(data),.data_valid(data_valid),.match(match_d));
    task check; begin
        samples=samples+1;
        if(match_d!==match_r) begin
            if(errors<5) $display("MISMATCH at %0t: d=%b v=%b ref=%b dut=%b",$time,data,data_valid,match_r,match_d);
            errors=errors+1;
        end
    end endtask
    always @(posedge clk) begin #1; check; end
    initial begin
        rst_n=0; data=0; data_valid=0;
        repeat(2) @(negedge clk);
        @(negedge clk); rst_n=1;
        for(i=3;i>=0;i=i-1) begin @(negedge clk); data=pat[i]; data_valid=1; end
        @(negedge clk); data_valid=0; data=$urandom;
        repeat(3) @(negedge clk);
        for(i=0;i<1500;i=i+1) begin @(negedge clk); data=$urandom; data_valid=($urandom%4)!=0; end
        for(i=0;i<300;i=i+1) begin @(negedge clk); data=$urandom; data_valid=1; end
        @(negedge clk); rst_n=0;
        repeat(3) @(negedge clk);
        $finish;
    end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
