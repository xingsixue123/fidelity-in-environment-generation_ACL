`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg [7:0] in_A,in_B; reg [1:0] in_operation; wire [7:0] o1,o2; integer errors=0,samples=0,i;
    RefModule r(.in_A(in_A),.in_B(in_B),.in_operation(in_operation),.out_c(o1));
    TopModule d(.in_A(in_A),.in_B(in_B),.in_operation(in_operation),.out_c(o2));
    always @(posedge clk) begin #1; samples=samples+1; if(o1!==o2) begin errors=errors+1; if(errors<5) $display("bad op=%b A=%h B=%h ref=%h dut=%h",in_operation,in_A,in_B,o1,o2); end end
    initial begin in_A=0;in_B=0;in_operation=0; for(i=0;i<1000;i=i+1) begin @(negedge clk); in_A=$urandom; in_B=$urandom; in_operation=$urandom; end repeat(3) @(negedge clk); $finish; end
    initial begin #30000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
