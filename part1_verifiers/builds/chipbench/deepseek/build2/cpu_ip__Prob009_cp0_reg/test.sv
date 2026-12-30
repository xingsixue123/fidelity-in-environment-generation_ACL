`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;
  reg rst, we_i;
  reg [4:0] waddr_i, raddr_i;
  reg [31:0] data_i, excepttype_i, current_inst_addr_i;
  reg [5:0] int_i;
  reg is_in_delayslot_i;
  wire [31:0] data_o_r, count_o_r, compare_o_r, status_o_r, cause_o_r, epc_o_r, config_o_r, prid_o_r;
  wire [31:0] data_o_d, count_o_d, compare_o_d, status_o_d, cause_o_d, epc_o_d, config_o_d, prid_o_d;
  wire timer_int_o_r, timer_int_o_d;
  integer errors=0, samples=0, k;

  RefModule r(.clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i),
    .data_i(data_i), .excepttype_i(excepttype_i), .int_i(int_i),
    .current_inst_addr_i(current_inst_addr_i), .is_in_delayslot_i(is_in_delayslot_i),
    .data_o(data_o_r), .count_o(count_o_r), .compare_o(compare_o_r), .status_o(status_o_r),
    .cause_o(cause_o_r), .epc_o(epc_o_r), .config_o(config_o_r), .prid_o(prid_o_r),
    .timer_int_o(timer_int_o_r));
  TopModule d(.clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i),
    .data_i(data_i), .excepttype_i(excepttype_i), .int_i(int_i),
    .current_inst_addr_i(current_inst_addr_i), .is_in_delayslot_i(is_in_delayslot_i),
    .data_o(data_o_d), .count_o(count_o_d), .compare_o(compare_o_d), .status_o(status_o_d),
    .cause_o(cause_o_d), .epc_o(epc_o_d), .config_o(config_o_d), .prid_o(prid_o_d),
    .timer_int_o(timer_int_o_d));

  task check;
    begin
      #1;
      samples=samples+1;
      if ({data_o_r,count_o_r,compare_o_r,status_o_r,cause_o_r,epc_o_r,config_o_r,prid_o_r,timer_int_o_r} !==
          {data_o_d,count_o_d,compare_o_d,status_o_d,cause_o_d,epc_o_d,config_o_d,prid_o_d,timer_int_o_d}) begin
        errors=errors+1;
        if(errors<8) $display("Mismatch time=%0t ref=%h/%h/%h/%h/%h/%h/%h/%h/%b dut=%h/%h/%h/%h/%h/%h/%h/%h/%b",
          $time,data_o_r,count_o_r,compare_o_r,status_o_r,cause_o_r,epc_o_r,config_o_r,prid_o_r,timer_int_o_r,
          data_o_d,count_o_d,compare_o_d,status_o_d,cause_o_d,epc_o_d,config_o_d,prid_o_d,timer_int_o_d);
      end
    end
  endtask
  always @(posedge clk) check;

  task automatic wr;
    input [4:0] a;
    input [31:0] v;
    begin
      @(negedge clk); we_i=1; waddr_i=a; data_i=v;
      @(negedge clk); we_i=0;
    end
  endtask

  initial begin
    rst=1; we_i=0; waddr_i=0; raddr_i=0; data_i=0; excepttype_i=0; int_i=0;
    current_inst_addr_i=0; is_in_delayslot_i=0;
    repeat(3) @(negedge clk);
    @(negedge clk); rst=0; raddr_i=5'd9;
    repeat(3) @(negedge clk);
    raddr_i=5'd11; repeat(2) @(negedge clk);
    raddr_i=5'd12; repeat(2) @(negedge clk);
    raddr_i=5'd13; repeat(2) @(negedge clk);
    raddr_i=5'd14; repeat(2) @(negedge clk);
    raddr_i=5'd15; repeat(2) @(negedge clk);
    raddr_i=5'd16; repeat(2) @(negedge clk);

    wr(5'd9,32'h12345678);
    raddr_i=5'd9; repeat(2) @(negedge clk);
    wr(5'd11,count_o_r + 32'd5);
    repeat(12) @(negedge clk);
    wr(5'd12,32'h10000001);
    wr(5'd13,32'h0000AA00);
    wr(5'd14,32'h11112222);

    @(negedge clk); int_i=6'h15; excepttype_i=32'h0; is_in_delayslot_i=0;
    repeat(3) @(negedge clk);
    @(negedge clk); excepttype_i=32'h8; current_inst_addr_i=32'h00001000; is_in_delayslot_i=0;
    @(negedge clk); excepttype_i=32'h0; raddr_i=5'd14; repeat(3) @(negedge clk);
    @(negedge clk); excepttype_i=32'hA; current_inst_addr_i=32'h00002000; is_in_delayslot_i=1;
    @(negedge clk); excepttype_i=32'h0; raddr_i=5'd14; repeat(3) @(negedge clk);
    @(negedge clk); excepttype_i=32'h1; current_inst_addr_i=32'h00003000; is_in_delayslot_i=0;
    @(negedge clk); excepttype_i=32'h0; raddr_i=5'd14; repeat(3) @(negedge clk);
    @(negedge clk); excepttype_i=32'hE;
    @(negedge clk); excepttype_i=32'h0; raddr_i=5'd12; repeat(3) @(negedge clk);
    @(negedge clk); excepttype_i=32'hC; current_inst_addr_i=32'h00004000; is_in_delayslot_i=0;
    @(negedge clk); excepttype_i=32'h0; raddr_i=5'd13; repeat(3) @(negedge clk);
    @(negedge clk); excepttype_i=32'hD; current_inst_addr_i=32'h00005000; is_in_delayslot_i=1;
    @(negedge clk); excepttype_i=32'h0; repeat(6) @(negedge clk);
    @(negedge clk); rst=1; repeat(3) @(negedge clk);
    @(negedge clk); rst=0; raddr_i=5'd9; repeat(3) @(negedge clk);
    $finish;
  end
  initial begin
    #2000000 $display("TIMEOUT"); $finish;
  end
  final begin
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
