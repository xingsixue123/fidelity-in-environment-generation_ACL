`timescale 1ns/1ps
module tb;
reg clk=0;
reg rst=0;
reg [5:0] stall=0;
reg flush=0;
reg [31:0] new_pc=0;
reg branch_flag_i=0;
reg [31:0] branch_target_address_i=0;
wire [31:0] pc_ref, pc_dut;
wire ce_ref, ce_dut;
integer errors=0, samples=0;
integer i,j,k;
reg checking=0, completed=0;
reg [31:0] rng=32'hb1657a29;
function [31:0] random_word;
 begin rng=rng ^ (rng<<13); rng=rng ^ (rng>>17); rng=rng ^ (rng<<5); random_word=rng; end
endfunction
RefModule  oracle (.clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc), .branch_flag_i(branch_flag_i), .branch_target_address_i(branch_target_address_i), .pc(pc_ref), .ce(ce_ref));
TopModule  candidate (.clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc), .branch_flag_i(branch_flag_i), .branch_target_address_i(branch_target_address_i), .pc(pc_dut), .ce(ce_dut));

task check;
 begin
   if (checking) begin
     samples=samples+1;
     if ((pc_ref !== pc_dut) || (ce_ref !== ce_dut)) begin
       if(errors<5) $display("Mismatch at %0t", $time);
       errors=errors+1;
     end
   end
 end
endtask
task tick;
 begin
   #2; check;
   clk=1; #2; check;
   clk=0; #2; check;
 end
endtask
task reset_again;
 begin
   rst=1; #1; 
   repeat(3) tick;
   rst=0; #1; check;
 end
endtask

initial begin
rst=1;repeat(3) tick;checking=1;check;rst=0;
repeat(10) tick;
for(i=0;i<64;i=i+1) for(j=0;j<4;j=j+1) begin stall=i;{flush,branch_flag_i}=j;new_pc=random_word();branch_target_address_i=random_word();tick;end
repeat(1200) begin stall=random_word();flush=random_word()%5==0;branch_flag_i=random_word();new_pc=random_word();branch_target_address_i=random_word();tick;end
reset_again;stall=0;flush=0;branch_flag_i=0;repeat(12) tick;
completed=1; $finish;
end
initial begin #100000000; $display("TIMEOUT"); $finish; end
final begin
 if(!completed) errors=errors+1;
 $display("Mismatches: %0d in %0d samples",errors,samples);
end
endmodule

