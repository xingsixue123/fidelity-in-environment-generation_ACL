`timescale 1ns/1ns
module tb;
  reg clk = 0;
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
  integer clocks = 0;
  integer errors = 0;
  integer i;
  wire tb_match = ({new_pc_ref, flush_ref, stall_ref} ===
                   ({new_pc_ref, flush_ref, stall_ref} ^
                    {new_pc_dut, flush_dut, stall_dut} ^
                    {new_pc_ref, flush_ref, stall_ref}));
  always #5 clk = ~clk;
  always @(negedge clk) begin
    clocks = clocks + 1;
    if (!tb_match) errors = errors + 1;
  end
  RefModule ref_i (.rst(rst), .excepttype_i(excepttype_i), .cp0_epc_i(cp0_epc_i),
                   .stallreq_from_if(stallreq_from_if), .stallreq_from_id(stallreq_from_id),
                   .stallreq_from_ex(stallreq_from_ex), .stallreq_from_mem(stallreq_from_mem),
                   .new_pc(new_pc_ref), .flush(flush_ref), .stall(stall_ref));
  TopModule top_i (.rst(rst), .excepttype_i(excepttype_i), .cp0_epc_i(cp0_epc_i),
                   .stallreq_from_if(stallreq_from_if), .stallreq_from_id(stallreq_from_id),
                   .stallreq_from_ex(stallreq_from_ex), .stallreq_from_mem(stallreq_from_mem),
                   .new_pc(new_pc_dut), .flush(flush_dut), .stall(stall_dut));
  task step(input integer unused);
    begin
      @(posedge clk);
      #1;
      clocks = clocks + 1;
      if (!tb_match) errors = errors + 1;
    end
  endtask
  task set_case(input integer case_index);
    begin
      excepttype_i = 32'd0;
      cp0_epc_i = 32'h1234;
      {stallreq_from_mem, stallreq_from_ex, stallreq_from_id, stallreq_from_if} = 4'b0000;
      case (case_index)
        1: stallreq_from_if = 1'b1;
        2: stallreq_from_id = 1'b1;
        3: stallreq_from_ex = 1'b1;
        4: stallreq_from_mem = 1'b1;
        5: excepttype_i = 32'h00000001;
        6: excepttype_i = 32'h00000008;
        7: excepttype_i = 32'h0000000a;
        8: excepttype_i = 32'h0000000d;
        9: excepttype_i = 32'h0000000c;
        10: excepttype_i = 32'h0000000e;
        default: ;
      endcase
    end
  endtask
  initial begin
    rst = 1;
    set_case(0);
    repeat (3) step(0);
    rst = 0;
    for (i = 0; i < 110; i = i + 1) begin
      set_case(i % 11);
      step(0);
    end
    #1 $finish;
  end
  initial begin
    #10000;
    $display("TIMEOUT");
    $finish;
  end
  final begin
    $display("Mismatches: %0d in %0d samples", errors, clocks);
  end
endmodule
