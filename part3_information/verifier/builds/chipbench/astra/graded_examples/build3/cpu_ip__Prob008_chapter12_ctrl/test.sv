`timescale 1ns/1ps
module tb;
reg rst;
reg [31:0] excepttype_i;
reg [31:0] cp0_epc_i;
reg stallreq_from_if;
reg stallreq_from_id;
reg stallreq_from_ex;
reg stallreq_from_mem;
wire [31:0] new_pc_ref, new_pc_dut;
wire flush_ref, flush_dut;
wire [5:0] stall_ref, stall_dut;
RefModule reference(
    .rst(rst),
    .excepttype_i(excepttype_i),
    .cp0_epc_i(cp0_epc_i),
    .stallreq_from_if(stallreq_from_if),
    .stallreq_from_id(stallreq_from_id),
    .stallreq_from_ex(stallreq_from_ex),
    .stallreq_from_mem(stallreq_from_mem),
    .new_pc(new_pc_ref),
    .flush(flush_ref),
    .stall(stall_ref)
);
TopModule candidate(
    .rst(rst),
    .excepttype_i(excepttype_i),
    .cp0_epc_i(cp0_epc_i),
    .stallreq_from_if(stallreq_from_if),
    .stallreq_from_id(stallreq_from_id),
    .stallreq_from_ex(stallreq_from_ex),
    .stallreq_from_mem(stallreq_from_mem),
    .new_pc(new_pc_dut),
    .flush(flush_dut),
    .stall(stall_dut)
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
    if ((new_pc_dut !== new_pc_ref) ||
        (flush_dut !== flush_ref) ||
        (stall_dut !== stall_ref)) begin
      errors=errors+1;
      if (errors<=6) $display("Mismatch at t=%0t, sample=%0d", $time, samples);
    end
    end
  end
endtask

integer i,j,k;
initial begin
  #1;
  rst=0; excepttype_i=0; cp0_epc_i=0; stallreq_from_if=0; stallreq_from_id=0; stallreq_from_ex=0; stallreq_from_mem=0;
 #1;

for(i=0;i<32;i=i+1)for(j=0;j<32;j=j+1)begin
 {rst,stallreq_from_mem,stallreq_from_ex,stallreq_from_id,stallreq_from_if}=j;excepttype_i=i;cp0_epc_i=rnd();#2;check();
end
for(i=0;i<1000;i=i+1)begin rst=rnd()%7==0;excepttype_i=(i%2)?0:rnd();{stallreq_from_mem,stallreq_from_ex,stallreq_from_id,stallreq_from_if}=rnd();cp0_epc_i=rnd();#2;check();end
  #2; check(); $finish;
end
initial begin #20000000; $display("TIMEOUT"); $finish; end
final begin $display("Mismatches: %0d in %0d samples", errors, samples); end
endmodule
