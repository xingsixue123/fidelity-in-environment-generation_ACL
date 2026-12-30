`timescale 1ns/1ps
module tb;
reg [1:0] d0,d1,d2,d3,sel; wire [1:0] r,d; integer errors=0,samples=0,i;
RefModule refm(d0,d1,d2,d3,sel,r); TopModule dut(d0,d1,d2,d3,sel,d);
initial begin
 for(i=0;i<1000;i=i+1) begin d0=$urandom;d1=$urandom;d2=$urandom;d3=$urandom;sel=$urandom;#1;samples=samples+1;if(r!==d)errors=errors+1;end
 $finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
