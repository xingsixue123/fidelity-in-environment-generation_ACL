`timescale 1ns/1ps
module tb;
  reg rst;
  reg [31:0] excepttype_i;
  reg [31:0] cp0_epc_i;
  reg stallreq_from_if;
  reg stallreq_from_id;
  reg stallreq_from_ex;
  reg stallreq_from_mem;
  wire [31:0] new_pc_ref;
  wire [31:0] new_pc_dut;
  wire flush_ref;
  wire flush_dut;
  wire [5:0] stall_ref;
  wire [5:0] stall_dut;
    integer i, r, s;
  integer errors = 0;
  integer samples = 0;
  time first_error = 0;
  task check;
    begin
      if ({new_pc_ref,flush_ref,stall_ref} !== {new_pc_dut,flush_dut,stall_dut}) begin
        errors = errors + 1;
        if (errors == 1) first_error = $time;
      end
      samples = samples + 1;
    end
  endtask
  RefModule gold (.rst(rst), .excepttype_i(excepttype_i), .cp0_epc_i(cp0_epc_i), .stallreq_from_if(stallreq_from_if), .stallreq_from_id(stallreq_from_id), .stallreq_from_ex(stallreq_from_ex), .stallreq_from_mem(stallreq_from_mem), .new_pc(new_pc_ref), .flush(flush_ref), .stall(stall_ref));
  TopModule dut (.rst(rst), .excepttype_i(excepttype_i), .cp0_epc_i(cp0_epc_i), .stallreq_from_if(stallreq_from_if), .stallreq_from_id(stallreq_from_id), .stallreq_from_ex(stallreq_from_ex), .stallreq_from_mem(stallreq_from_mem), .new_pc(new_pc_dut), .flush(flush_dut), .stall(stall_dut));
  initial begin
    rst = 1'b0;
    excepttype_i = 32'd0;
    cp0_epc_i = 32'd0;
    stallreq_from_if = 1'b0;
    stallreq_from_id = 1'b0;
    stallreq_from_ex = 1'b0;
    stallreq_from_mem = 1'b0;
    for (i=0;i<24;i=i+1) begin
      case (i)
        0: excepttype_i=32'h00000000;
        1: excepttype_i=32'h00000001;
        2: excepttype_i=32'h00000008;
        3: excepttype_i=32'h0000000a;
        4: excepttype_i=32'h0000000c;
        5: excepttype_i=32'h0000000d;
        6: excepttype_i=32'h0000000e;
        7: excepttype_i=32'h00000002;
        8: excepttype_i=32'hffffffff;
        default: excepttype_i=$urandom;
      endcase
      cp0_epc_i = $urandom;
      for (r=0;r<2;r=r+1)
        for (s=0;s<16;s=s+1) begin
          rst = r[0];
          stallreq_from_if = s[0]; stallreq_from_id = s[1];
          stallreq_from_ex = s[2]; stallreq_from_mem = s[3];
          #1 check;
        end
    end
    $finish;
  end
  final begin
    if (errors != 0) $display("Hint: first mismatch at %0t", first_error);
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
  initial begin
    #200000;
    $display("TIMEOUT");
    $finish;
  end
endmodule
