`timescale 1ns/1ps
module tb;
    reg clk_in=0; always #5 clk_in=~clk_in;
    reg rst; wire c1,c2; integer errors=0,samples=0,i;
    RefModule r(.clk_in(clk_in),.rst(rst),.clk_out7(c1));
    TopModule d(.clk_in(clk_in),.rst(rst),.clk_out7(c2));
    always @(posedge clk_in) begin #1; samples=samples+1; if(c1!==c2) begin errors=errors+1; if(errors<5) $display("bad p t=%0t ref=%b dut=%b",$time,c1,c2); end end
    always @(negedge clk_in) begin #1; samples=samples+1; if(c1!==c2) begin errors=errors+1; if(errors<5) $display("bad n t=%0t ref=%b dut=%b",$time,c1,c2); end end
    initial begin rst=0; repeat(3) @(negedge clk_in); rst=1; repeat(150) @(negedge clk_in); $finish; end
    initial begin #30000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
