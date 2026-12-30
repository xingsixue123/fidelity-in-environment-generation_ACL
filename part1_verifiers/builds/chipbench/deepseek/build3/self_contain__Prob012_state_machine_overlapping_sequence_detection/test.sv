`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst,data; wire f1,f2; integer errors=0,samples=0,i;
    reg [0:11] seq;
    RefModule r(.clk(clk),.rst(rst),.data(data),.flag(f1));
    TopModule d(.clk(clk),.rst(rst),.data(data),.flag(f2));
    always @(posedge clk) begin #1; samples=samples+1; if(f1!==f2) begin errors=errors+1; if(errors<5) $display("bad t=%0t d=%b ref=%b dut=%b",$time,data,f1,f2); end end
    initial begin
        rst=0; data=0; repeat(3) @(negedge clk); rst=1;
        seq=12'b1011_0111_1011; data=seq[0];
        for(i=1;i<12;i=i+1) begin @(negedge clk); data=seq[i]; end
        for(i=0;i<200;i=i+1) begin @(negedge clk); data=$urandom; end
        repeat(4) @(negedge clk); $finish;
    end
    initial begin #30000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
