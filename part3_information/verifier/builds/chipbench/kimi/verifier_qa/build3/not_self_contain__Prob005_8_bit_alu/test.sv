`timescale 1ns/1ps
module tb;
    reg [7:0] in_A,in_B;
    reg [1:0] in_operation;
    wire [7:0] ry,dy;
    integer errors=0,samples=0,i;
    RefModule r(.in_A(in_A),.in_B(in_B),.in_operation(in_operation),.out_c(ry));
    TopModule d(.in_A(in_A),.in_B(in_B),.in_operation(in_operation),.out_c(dy));
    initial begin
        for(i=0;i<1000;i=i+1) begin
            in_A=$urandom;in_B=$urandom;in_operation=i;
            #1;samples=samples+1;
            if(ry!==(ry^dy^ry))errors=errors+1;
        end
        $finish;
    end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
