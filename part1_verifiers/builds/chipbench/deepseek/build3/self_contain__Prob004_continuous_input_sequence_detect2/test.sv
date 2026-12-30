`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n,data,data_valid; wire m1,m2; integer errors=0,samples=0,i;
    reg [0:23] seq;
    RefModule r(.clk(clk),.rst_n(rst_n),.data(data),.data_valid(data_valid),.match(m1));
    TopModule d(.clk(clk),.rst_n(rst_n),.data(data),.data_valid(data_valid),.match(m2));
    always @(posedge clk) begin #1; samples=samples+1; if(m1!==m2) begin errors=errors+1; if(errors<5) $display("bad t=%0t d=%b v=%b ref=%b dut=%b",$time,data,data_valid,m1,m2); end end
    initial begin
        rst_n=0; data=0; data_valid=0; repeat(3) @(negedge clk); rst_n=1;
        seq=24'b0110_0011_0110_1010_0110_0110; data=seq[0]; data_valid=1;
        for(i=1;i<24;i=i+1) begin @(negedge clk); data=seq[i]; end
        repeat(3) @(negedge clk); data_valid=0;
        repeat(4) @(negedge clk); data_valid=1;
        for(i=0;i<180;i=i+1) begin @(negedge clk); data=$urandom; data_valid=$urandom; end
        repeat(4) @(negedge clk); $finish;
    end
    initial begin #30000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
