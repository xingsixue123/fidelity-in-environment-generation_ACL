`timescale 1ns/1ps
module tb;
reg rst = 0;
reg [31:0] excepttype_i = 0;
reg [31:0] cp0_epc_i = 0;
reg stallreq_from_if = 0;
reg stallreq_from_id = 0;
reg stallreq_from_ex = 0;
reg stallreq_from_mem = 0;
wire [31:0] new_pc_ref;
wire [31:0] new_pc_dut;
wire flush_ref;
wire flush_dut;
wire [5:0] stall_ref;
wire [5:0] stall_dut;
RefModule oracle(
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
TopModule dut(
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
bit checking=0, completed=0;
integer i,j,k,t;
reg [31:0] rng=32'h72a40d19;
function [31:0] rnd;
 begin rng=rng^(rng<<13); rng=rng^(rng>>17); rng=rng^(rng<<5); rnd=rng; end
endfunction
function [31:0] edgeval(input integer x);
 begin case(x%10)
 0:edgeval=0;1:edgeval=1;2:edgeval=32'hffffffff;3:edgeval=32'h80000000;
 4:edgeval=32'h7fffffff;5:edgeval=32'haaaaaaaa;6:edgeval=32'h55555555;
 7:edgeval=31;8:edgeval=32;default:edgeval=32'hffffffe0; endcase end
endfunction
task check;
 reg bad;
 begin if(checking) begin
 bad=0; samples=samples+1;
 if(flush_dut!==flush_ref || stall_dut!==stall_ref) bad=1;
if(rst || excepttype_i==0 || excepttype_i==1 || excepttype_i==8 || excepttype_i==10 || excepttype_i==12 || excepttype_i==13 || excepttype_i==14)
 if(new_pc_dut!==new_pc_ref) bad=1;
 if(bad) errors=errors+1;
 end end
endtask
task tick; begin #2; check(); end endtask


initial begin

checking=1;
for(i=0;i<2;i=i+1) for(j=0;j<16;j=j+1) for(k=0;k<17;k=k+1) begin
rst=i; {stallreq_from_mem,stallreq_from_ex,stallreq_from_id,stallreq_from_if}=j; excepttype_i=k; cp0_epc_i=rnd(); tick(); end
completed=1; $finish;
end
initial begin #20000000; $display("TIMEOUT"); $finish; end
final begin
 if(!completed) $display("TIMEOUT: test did not complete");
 $display("Mismatches: %0d in %0d samples",errors,samples);
end
endmodule
