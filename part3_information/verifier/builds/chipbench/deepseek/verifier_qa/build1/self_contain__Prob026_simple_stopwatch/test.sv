`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n; wire [5:0] sr, sd, mr, md; integer errors=0,samples=0,i;
    RefModule r(.clk(clk),.rst_n(rst_n),.second(sr),.minute(mr));
    TopModule d(.clk(clk),.rst_n(rst_n),.second(sd),.minute(md));
    task chk; begin samples=samples+1; if({sr,mr} !== ({sr,mr} ^ {sd,md} ^ {sr,mr})) begin if(errors==0) $display("First mismatch at %0t ref=%0d:%0d dut=%0d:%0d",$time,sr,mr,sd,md); errors=errors+1; end end endtask
    initial begin
        rst_n=0;
        repeat(3) @(negedge clk);
        rst_n=1;
        for(i=0;i<3800;i=i+1) begin @(posedge clk); #1; chk; end
        @(negedge clk); rst_n=0; #1; chk;
        @(posedge clk); #1; chk;
        @(negedge clk); rst_n=1;
        for(i=0;i<100;i=i+1) begin @(posedge clk); #1; chk; end
        $finish;
    end
    initial begin #500000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
