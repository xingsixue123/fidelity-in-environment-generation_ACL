`timescale 1ns/1ps
module tb;
  reg rst=0;
  reg [31:0] excepttype_i=0;
  reg [31:0] cp0_epc_i=0;
  reg stallreq_from_if=0;
  reg stallreq_from_id=0;
  reg stallreq_from_ex=0;
  reg stallreq_from_mem=0;
  wire [31:0] new_pc_ref;
  wire [31:0] new_pc_dut;
  wire flush_ref;
  wire flush_dut;
  wire [5:0] stall_ref;
  wire [5:0] stall_dut;
  integer errors=0, samples=0;
  integer i,j,k;
  reg [31:0] seed=32'h58ab1e37;
  function automatic [31:0] rng;
    begin seed=seed^(seed<<13); seed=seed^(seed>>17); seed=seed^(seed<<5); rng=seed; end
  endfunction
  // Only X bits in the reference are wildcards; Z must match exactly.
  function automatic same(input [255:0] a,b, input integer n);
    integer bitno;
    begin same=1; for(bitno=0;bitno<n;bitno=bitno+1)
      if(a[bitno] !== 1'bx && a[bitno] !== b[bitno]) same=0;
    end
  endfunction

  RefModule ref_inst(.rst(rst), .excepttype_i(excepttype_i), .cp0_epc_i(cp0_epc_i), .stallreq_from_if(stallreq_from_if), .stallreq_from_id(stallreq_from_id), .stallreq_from_ex(stallreq_from_ex), .stallreq_from_mem(stallreq_from_mem), .new_pc(new_pc_ref), .flush(flush_ref), .stall(stall_ref));
  TopModule dut_inst(.rst(rst), .excepttype_i(excepttype_i), .cp0_epc_i(cp0_epc_i), .stallreq_from_if(stallreq_from_if), .stallreq_from_id(stallreq_from_id), .stallreq_from_ex(stallreq_from_ex), .stallreq_from_mem(stallreq_from_mem), .new_pc(new_pc_dut), .flush(flush_dut), .stall(stall_dut));


  task check;
    begin
      samples=samples+1;
      if (!same(new_pc_ref, new_pc_dut, 32) ||
          !same(flush_ref, flush_dut, 1) ||
          !same(stall_ref, stall_dut, 6)) begin
        errors=errors+1;
        if(errors<=8) $display("Mismatch at %0t", $time);
      end
      
    end
  endtask


  initial begin


for(i=0;i<2;i=i+1) for(j=0;j<7;j=j+1) for(k=0;k<16;k=k+1) begin
 rst=i; {stallreq_from_mem,stallreq_from_ex,stallreq_from_id,stallreq_from_if}=k;
 case(j) 0:excepttype_i=0; 1:excepttype_i=1; 2:excepttype_i=8; 3:excepttype_i=10; 4:excepttype_i=12; 5:excepttype_i=13; 6:excepttype_i=14; endcase
 cp0_epc_i=rng(); #2; check;
end

    #12; $finish;
  end
  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
