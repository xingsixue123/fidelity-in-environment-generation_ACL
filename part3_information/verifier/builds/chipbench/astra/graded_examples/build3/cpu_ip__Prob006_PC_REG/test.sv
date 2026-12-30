`timescale 1ns/1ps
module tb;
reg clk = 0;
reg rst;
reg [5:0] stall;
reg flush;
reg [31:0] new_pc;
reg branch_flag_i;
reg [31:0] branch_target_address_i;
wire [31:0] pc_ref, pc_dut;
wire ce_ref, ce_dut;
RefModule reference(
    .clk(clk),
    .rst(rst),
    .stall(stall),
    .flush(flush),
    .new_pc(new_pc),
    .branch_flag_i(branch_flag_i),
    .branch_target_address_i(branch_target_address_i),
    .pc(pc_ref),
    .ce(ce_ref)
);
TopModule candidate(
    .clk(clk),
    .rst(rst),
    .stall(stall),
    .flush(flush),
    .new_pc(new_pc),
    .branch_flag_i(branch_flag_i),
    .branch_target_address_i(branch_target_address_i),
    .pc(pc_dut),
    .ce(ce_dut)
);
integer errors=0, samples=0;
reg checking=1;
reg [31:0] rng=32'hc0ffee37;
function automatic [31:0] rnd;
  begin
    rng=rng^(rng<<13); rng=rng^(rng>>17); rng=rng^(rng<<5); rnd=rng;
  end
endfunction
task check;
  begin
    if(checking) begin
    samples=samples+1;
    if ((pc_dut !== pc_ref) ||
        (ce_dut !== ce_ref)) begin
      errors=errors+1;
      if (errors<=6) $display("Mismatch at t=%0t, sample=%0d", $time, samples);
    end
    end
  end
endtask
// Inputs change with the clock low; sample both before and after active edges.
task tick;
  begin
    #2; check(); #2; clk=1; #1; check();
    #4; clk=0; #1; check();
  end
endtask
task reset_dut;
  begin
    if(samples==0) checking=0;
    rst=1; #1; 
    repeat (2) tick(); checking=1; check();
    rst=0; #1; check();
  end
endtask

integer i,j,k;
initial begin
  #1;
  rst=0; stall=0; flush=0; new_pc=0; branch_flag_i=0; branch_target_address_i=0;
 #1;
reset_dut();
repeat(8)tick();
for(i=0;i<64;i=i+1)for(j=0;j<4;j=j+1)begin
 stall=i;{flush,branch_flag_i}=j;new_pc=rnd();branch_target_address_i=rnd();tick();
end
for(i=0;i<1200;i=i+1)begin
 stall=rnd();flush=rnd()%7==0;branch_flag_i=rnd()%3==0;new_pc=rnd();branch_target_address_i=rnd();tick();
 if(i%79==0)reset_dut();
end
stall=0;flush=1;new_pc=32'hfffffffc;tick();flush=0;branch_flag_i=0;repeat(5)tick();
  #2; check(); $finish;
end
initial begin #20000000; $display("TIMEOUT"); $finish; end
final begin $display("Mismatches: %0d in %0d samples", errors, samples); end
endmodule
