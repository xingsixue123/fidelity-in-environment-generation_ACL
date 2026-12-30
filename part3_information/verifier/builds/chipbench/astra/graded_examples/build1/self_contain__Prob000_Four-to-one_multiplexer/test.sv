`timescale 1ns/1ps
module tb;
reg [1:0] d0=0;
reg [1:0] d1=0;
reg [1:0] d2=0;
reg [1:0] d3=0;
reg [1:0] sel=0;
wire [1:0] mux_out_ref, mux_out_dut;
integer errors=0, samples=0;
integer i,j,k;
reg checking=0, completed=0;
reg [31:0] rng=32'hb1657a29;
function [31:0] random_word;
 begin rng=rng ^ (rng<<13); rng=rng ^ (rng>>17); rng=rng ^ (rng<<5); random_word=rng; end
endfunction
RefModule  oracle (.d0(d0), .d1(d1), .d2(d2), .d3(d3), .sel(sel), .mux_out(mux_out_ref));
TopModule  candidate (.d0(d0), .d1(d1), .d2(d2), .d3(d3), .sel(sel), .mux_out(mux_out_dut));

task check;
 begin
   if (checking) begin
     samples=samples+1;
     if ((mux_out_ref !== mux_out_dut)) begin
       if(errors<5) $display("Mismatch at %0t", $time);
       errors=errors+1;
     end
   end
 end
endtask

initial begin
checking=1;
for(i=0;i<1024;i=i+1) begin {sel,d3,d2,d1,d0}=i; #2; check; end
completed=1; $finish;
end
initial begin #100000000; $display("TIMEOUT"); $finish; end
final begin
 if(!completed) errors=errors+1;
 $display("Mismatches: %0d in %0d samples",errors,samples);
end
endmodule

