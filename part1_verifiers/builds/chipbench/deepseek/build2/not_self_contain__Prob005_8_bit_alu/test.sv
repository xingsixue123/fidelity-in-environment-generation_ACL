`timescale 1ns/1ps
module tb;
  reg [7:0] in_A,in_B; reg [1:0] in_operation;
  wire [7:0] out_r,out_d;
  integer errors=0,samples=0,k;
  RefModule r(.in_A(in_A),.in_B(in_B),.in_operation(in_operation),.out_c(out_r));
  TopModule d(.in_A(in_A),.in_B(in_B),.in_operation(in_operation),.out_c(out_d));
  task automatic apply; input [7:0] aa,bb; input [1:0] op; begin
    in_A=aa; in_B=bb; in_operation=op; #1; samples=samples+1;
    if(out_r!==out_d) begin errors=errors+1; if(errors<8) $display("Mismatch A=%h B=%h op=%b ref=%h dut=%h",aa,bb,op,out_r,out_d); end
  end endtask
  initial begin
    in_A=0;in_B=0;in_operation=0;
    apply(8'h00,8'h00,0); apply(8'hFF,8'hFF,0); apply(8'hAA,8'h55,0);
    apply(8'h00,8'h00,1); apply(8'hFF,8'hFF,1); apply(8'hAA,8'h55,1);
    apply(8'h00,8'h00,2); apply(8'hFF,8'h01,2); apply(8'hAA,8'h55,2);
    apply(8'h00,8'h00,3); apply(8'h00,8'h01,3); apply(8'hAA,8'h55,3);
    for(k=0;k<5000;k=k+1) apply($urandom,$urandom,$urandom);
    $finish;
  end
  final begin
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
