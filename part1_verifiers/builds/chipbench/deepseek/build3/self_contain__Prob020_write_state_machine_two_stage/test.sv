`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst,data; wire f1,f2; integer errors=0,samples=0,i;
    RefModule r(.clk(clk),.rst(rst),.data(data),.flag(f1));
    TopModule d(.clk(clk),.rst(rst),.data(data),.flag(f2));
    always @(posedge clk) begin #1; samples=samples+1; if(f1!==f2) begin errors=errors+1; if(errors<5) $display("bad t=%0t data=%b ref=%b dut=%b",$time,data,f1,f2); end end
    always @(negedge rst) begin #1; samples=samples+1; if(f1!==f2) errors=errors+1; end
    initial begin rst=0; data=0; repeat(3) @(negedge clk); rst=1; repeat(5) @(negedge clk); data=1; repeat(6) @(negedge clk); data=0; repeat(4) @(negedge clk); for(i=0;i<100;i=i+1) begin @(negedge clk); data=$urandom; end @(negedge clk); rst=0; repeat(2) @(negedge clk); rst=1; repeat(3) @(negedge clk); $finish; end
    initial begin #30000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
