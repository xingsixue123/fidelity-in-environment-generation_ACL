`timescale 1ns/1ps
module tb;
    reg [7:0] A; wire [15:0] B_r,B_d;
    wire [15:0] all_r=B_r, all_d=B_d;
    RefModule r(.A(A),.B(B_r)); TopModule d(.A(A),.B(B_d));
    integer errors=0,samples=0,i;
    task check; begin samples=samples+1; if(all_r!==all_d) begin errors=errors+1; if(errors<=10) $display("MISMATCH t=%0t A=%h ref=%h dut=%h",$time,A,all_r,all_d); end end endtask
    initial begin
        for(i=0;i<256;i=i+1) begin A=i[7:0]; #1; check; end
        for(i=0;i<500;i=i+1) begin A=$urandom; #1; check; end
        $finish;
    end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
    initial begin #1000000; $display("TIMEOUT"); $finish; end
endmodule
