`timescale 1ns/1ps
module tb;
reg completed=0;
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
RefModule oracle(.rst(rst), .excepttype_i(excepttype_i), .cp0_epc_i(cp0_epc_i), .stallreq_from_if(stallreq_from_if), .stallreq_from_id(stallreq_from_id), .stallreq_from_ex(stallreq_from_ex), .stallreq_from_mem(stallreq_from_mem), .new_pc(new_pc_ref), .flush(flush_ref), .stall(stall_ref));
TopModule dut(.rst(rst), .excepttype_i(excepttype_i), .cp0_epc_i(cp0_epc_i), .stallreq_from_if(stallreq_from_if), .stallreq_from_id(stallreq_from_id), .stallreq_from_ex(stallreq_from_ex), .stallreq_from_mem(stallreq_from_mem), .new_pc(new_pc_dut), .flush(flush_dut), .stall(stall_dut));
wire [38:0] expected = {new_pc_ref, flush_ref, stall_ref};
wire [38:0] actual = {new_pc_dut, flush_dut, stall_dut};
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
task step; begin #2; check(); end endtask

initial begin
rst='0; excepttype_i='0; cp0_epc_i='0; stallreq_from_if='0; stallreq_from_id='0; stallreq_from_ex='0; stallreq_from_mem='0;
#1; checking=1;

for(i=0;i<32;i=i+1)for(j=0;j<9;j=j+1)begin
{rst,stallreq_from_if,stallreq_from_id,stallreq_from_ex,stallreq_from_mem}=i;cp0_epc_i=rnd();
case(j)0:excepttype_i=0;1:excepttype_i=1;2:excepttype_i=8;3:excepttype_i=10;4:excepttype_i=12;5:excepttype_i=13;6:excepttype_i=14;7:excepttype_i=2;8:excepttype_i=32'h80000000;endcase step();end
#1; completed=1; $finish;
end
initial begin #10000000; $display("TIMEOUT"); $finish; end
final begin if(!completed)errors=errors+1; $display("Mismatches: %0d in %0d samples",errors,samples); end
endmodule
