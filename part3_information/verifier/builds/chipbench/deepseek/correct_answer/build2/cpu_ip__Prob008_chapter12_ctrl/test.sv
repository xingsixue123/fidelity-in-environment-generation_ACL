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

  integer errors = 0;
  integer samples = 0;

  task check;
    begin
      samples = samples + 1;
      if ({new_pc_ref, flush_ref, stall_ref} !== {new_pc_dut, flush_dut, stall_dut}) begin
        errors = errors + 1;
        if (errors <= 10) $display("MISMATCH t=%0t ref=%h dut=%h", $time, {new_pc_ref, flush_ref, stall_ref}, {new_pc_dut, flush_dut, stall_dut});
      end
    end
  endtask

  RefModule ref_module (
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
  TopModule dut (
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

  initial begin
    rst = 0;
    excepttype_i = 0;
    cp0_epc_i = 0;
    stallreq_from_if = 0;
    stallreq_from_id = 0;
    stallreq_from_ex = 0;
    stallreq_from_mem = 0;
    begin : stim_blk
      integer i, j;
      rst = 1; excepttype_i = 0; cp0_epc_i = 0;
      stallreq_from_if = 0; stallreq_from_id = 0; stallreq_from_ex = 0; stallreq_from_mem = 0;
      #1; check;
      rst = 0;
      cp0_epc_i = 32'hdeadbeef;
      excepttype_i = 32'h00000001; #1; check;
      excepttype_i = 32'h00000008; #1; check;
      excepttype_i = 32'h0000000a; #1; check;
      excepttype_i = 32'h0000000c; #1; check;
      excepttype_i = 32'h0000000d; #1; check;
      excepttype_i = 32'h0000000e; #1; check;
      excepttype_i = 0;
      for (i = 0; i < 16; i = i + 1) begin
        {stallreq_from_if, stallreq_from_id, stallreq_from_ex, stallreq_from_mem} = i[3:0];
        #1; check;
      end
      repeat (300) begin
        rst = ($urandom % 20) == 0;
        case ($urandom % 7)
          0: excepttype_i = 32'h00000001;
          1: excepttype_i = 32'h00000008;
          2: excepttype_i = 32'h0000000a;
          3: excepttype_i = 32'h0000000c;
          4: excepttype_i = 32'h0000000d;
          5: excepttype_i = 32'h0000000e;
          default: excepttype_i = 0;
        endcase
        cp0_epc_i = $urandom;
        stallreq_from_if = $urandom;
        stallreq_from_id = $urandom;
        stallreq_from_ex = $urandom;
        stallreq_from_mem = $urandom;
        #1; check;
      end
    end
    $finish;
  end

  initial begin
    #1000000;
    $display("TIMEOUT");
    $finish;
  end

  final begin
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
