`timescale 1ns/1ps
module tb;
reg completed=0;
reg clk;
reg rst;
reg [5:0] stall;
reg flush;
reg [31:0] new_pc;
reg branch_flag_i;
reg [31:0] branch_target_address_i;
wire [31:0] pc_ref, pc_dut;
wire ce_ref, ce_dut;
RefModule oracle(.clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc), .branch_flag_i(branch_flag_i), .branch_target_address_i(branch_target_address_i), .pc(pc_ref), .ce(ce_ref));
TopModule dut(.clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc), .branch_flag_i(branch_flag_i), .branch_target_address_i(branch_target_address_i), .pc(pc_dut), .ce(ce_dut));
wire [32:0] expected = {pc_ref, ce_ref};
wire [32:0] actual = {pc_dut, ce_dut};
integer errors=0, samples=0, i,j,k,n;
reg checking=0;
reg [31:0] rng=32'h6384e2ab;
function automatic [31:0] rnd;
    begin rng = rng ^ (rng << 13); rng = rng ^ (rng >> 17); rng = rng ^ (rng << 5); rnd=rng; end
endfunction
// Only X bits in the oracle denote unspecified data (e.g. unread FIFO RAM).
// Z is an observable bus value and is checked exactly.
task check;
    integer bitno; reg bad;
    begin
      if(checking) begin
        bad=0;
        for(bitno=0;bitno<$bits(expected);bitno=bitno+1)
          if(expected[bitno] !== 1'bx && actual[bitno] !== expected[bitno]) bad=1;

        samples=samples+1;
        if(bad) begin
          if(errors<8) $display("Mismatch t=%0t expected=%h actual=%h",$time,expected,actual);
          errors=errors+1;
        end
      end
    end
endtask
task step;
    begin
      #2; check(); clk=1; #2; check(); clk=0; #2; check();
    end
endtask
task reset_dut;
    begin
      rst=1; #1; 
      
      step(); step(); checking=1; check();
      rst=0; #1; check();
    end
endtask

initial begin
clk='0; rst='0; stall='0; flush='0; new_pc='0; branch_flag_i='0; branch_target_address_i='0;
rst=0; #1; reset_dut();

repeat(8)step();for(i=0;i<64;i=i+1)for(j=0;j<4;j=j+1)begin stall=i;{flush,branch_flag_i}=j;new_pc=rnd();branch_target_address_i=rnd();step();end
stall=0;flush=1;new_pc=32'hfffffffc;step();flush=0;repeat(4)step();
for(i=0;i<700;i=i+1) begin stall=rnd();flush=(rnd()%4==0);branch_flag_i=rnd();new_pc=rnd();branch_target_address_i=rnd(); if(i==173 || i==417) reset_dut(); step(); end
#1; completed=1; $finish;
end
initial begin #10000000; $display("TIMEOUT"); $finish; end
final begin if(!completed)errors=errors+1; $display("Mismatches: %0d in %0d samples",errors,samples); end
endmodule
