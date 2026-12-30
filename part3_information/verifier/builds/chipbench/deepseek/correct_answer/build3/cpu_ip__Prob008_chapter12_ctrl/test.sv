`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;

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

  integer errors = 0;
  integer samples = 0;
  integer i, j, k, guard, ep;
  reg checking = 0;
  reg [63:0] rnd;

  function automatic [31:0] rand_exc;
    input integer dummy;
    integer z;
    begin
      z = $urandom % 16;
      rand_exc = 32'd0;
      case (z)
        0: rand_exc = 32'h00000001;
        1: rand_exc = 32'h00000008;
        2: rand_exc = 32'h0000000a;
        3: rand_exc = 32'h0000000c;
        4: rand_exc = 32'h0000000d;
        5: rand_exc = 32'h0000000e;
        default: rand_exc = $urandom % 4;
      endcase
    end
  endfunction


  wire [38:0] ref_vec = {new_pc_ref, flush_ref, stall_ref};
  wire [38:0] dut_vec = {new_pc_dut, flush_dut, stall_dut};

  RefModule r (.rst(rst), .excepttype_i(excepttype_i), .cp0_epc_i(cp0_epc_i), .stallreq_from_if(stallreq_from_if), .stallreq_from_id(stallreq_from_id), .stallreq_from_ex(stallreq_from_ex), .stallreq_from_mem(stallreq_from_mem), .new_pc(new_pc_ref), .flush(flush_ref), .stall(stall_ref));
  TopModule d (.rst(rst), .excepttype_i(excepttype_i), .cp0_epc_i(cp0_epc_i), .stallreq_from_if(stallreq_from_if), .stallreq_from_id(stallreq_from_id), .stallreq_from_ex(stallreq_from_ex), .stallreq_from_mem(stallreq_from_mem), .new_pc(new_pc_dut), .flush(flush_dut), .stall(stall_dut));

  task check;
    begin
      if (checking) begin
        samples = samples + 1;
        if (ref_vec !== dut_vec) begin
          errors = errors + 1;
          if (errors <= 8) $display("MISMATCH t=%0t ref=%h dut=%h", $time, ref_vec, dut_vec);
        end
      end
    end
  endtask

  always @(posedge clk) begin #1; check; end

  initial begin
    rst = 0;
    excepttype_i = 0;
    cp0_epc_i = 0;
    stallreq_from_if = 0;
    stallreq_from_id = 0;
    stallreq_from_ex = 0;
    stallreq_from_mem = 0;
    #1 checking = 1;
    @(negedge clk);
    rst = 0; cp0_epc_i = 32'h12345678;
    excepttype_i = 32'h1;  stallreq_from_if=0; stallreq_from_id=0; stallreq_from_ex=0; stallreq_from_mem=0; @(negedge clk);
    excepttype_i = 32'h8;  @(negedge clk);
    excepttype_i = 32'h0a; @(negedge clk);
    excepttype_i = 32'h0c; @(negedge clk);
    excepttype_i = 32'h0d; @(negedge clk);
    excepttype_i = 32'h0e; @(negedge clk);
    excepttype_i = 0;
    for (i = 0; i < 16; i = i + 1) begin
      stallreq_from_if = i[0]; stallreq_from_id = i[1]; stallreq_from_ex = i[2]; stallreq_from_mem = i[3];
      @(negedge clk);
    end
    stallreq_from_if=0; stallreq_from_id=0; stallreq_from_ex=0; stallreq_from_mem=0;
    rst = 1; @(negedge clk); rst = 0; @(negedge clk);

    repeat (500) begin
      rst = ($urandom % 8 == 0);
      excepttype_i = rand_exc(0);
      cp0_epc_i = $urandom;
      stallreq_from_if = ($urandom & 1);
      stallreq_from_id = ($urandom & 1);
      stallreq_from_ex = ($urandom & 1);
      stallreq_from_mem = ($urandom & 1);
      @(negedge clk);
    end
    @(negedge clk); #1 checking = 0; $finish;
  end

  initial begin
    #5000000 $display("TIMEOUT"); $finish;
  end

  final begin
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
