`timescale 1ns/1ps
module tb;
    reg [7:0] in_A,in_B; reg [1:0] in_operation;
    wire [7:0] out_c_r,out_c_d;
    wire [7:0] all_r=out_c_r, all_d=out_c_d;
    RefModule r(.in_A(in_A),.in_B(in_B),.in_operation(in_operation),.out_c(out_c_r));
    TopModule d(.in_A(in_A),.in_B(in_B),.in_operation(in_operation),.out_c(out_c_d));
    integer errors=0,samples=0,i;
    task check; begin samples=samples+1; if(all_r!==all_d) begin errors=errors+1; if(errors<=10) $display("MISMATCH t=%0t op=%b A=%h B=%h ref=%h dut=%h",$time,in_operation,in_A,in_B,all_r,all_d); end end endtask
    initial begin
        for(i=0;i<4;i=i+1) begin in_operation=i[1:0]; in_A=8'hff;in_B=8'h01;#1;check; in_A=8'h80;in_B=8'h80;#1;check; in_A=0;in_B=0;#1;check; end
        for(i=0;i<2000;i=i+1) begin in_operation=$urandom;in_A=$urandom;in_B=$urandom; #1;check; end
        $finish;
    end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
    initial begin #1000000; $display("TIMEOUT"); $finish; end
endmodule
