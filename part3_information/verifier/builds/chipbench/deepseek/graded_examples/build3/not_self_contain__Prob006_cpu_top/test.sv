`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;
  reg reset_n, inputReady;
  wire ref_readM, dut_readM;
  wire [15:0] ref_address, dut_address;
  wire [15:0] ref_data, dut_data;
  wire [15:0] ref_num, dut_num, ref_out, dut_out;
  reg [15:0] mem [0:255];
  reg [15:0] ref_mem [0:255];
  reg [15:0] dut_mem [0:255];
  reg [15:0] ref_outs [0:31];
  reg [15:0] dut_outs [0:31];
  reg phase2 = 0;
  integer ref_cnt = 0, dut_cnt = 0;
  integer errors = 0, samples = 0;
  reg check_en = 0;
  integer i;

  localparam [3:0] OP_R = 4'd15, OP_ADI = 4'd4, OP_BNE = 4'd0, OP_BEQ = 4'd1, OP_JAL = 4'd10;
  localparam [5:0] FN_ADD = 6'd0, FN_SUB = 6'd1, FN_AND = 6'd2, FN_ORR = 6'd3;
  localparam [5:0] FN_NOT = 6'd4, FN_TCP = 6'd5, FN_SHL = 6'd6, FN_SHR = 6'd7;
  localparam [5:0] FN_WWD = 6'd28, FN_HLT = 6'd29;

  RefModule r(.readM(ref_readM), .address(ref_address), .data(ref_data), .inputReady(inputReady),
              .reset_n(reset_n), .clk(clk), .num_inst(ref_num), .output_port(ref_out));
  TopModule d(.readM(dut_readM), .address(dut_address), .data(dut_data), .inputReady(inputReady),
              .reset_n(reset_n), .clk(clk), .num_inst(dut_num), .output_port(dut_out));

  assign ref_data = ref_readM ? (phase2 ? ref_mem[ref_address[7:0]] : mem[ref_address[7:0]]) : 16'bz;
  assign dut_data = dut_readM ? (phase2 ? dut_mem[dut_address[7:0]] : mem[dut_address[7:0]]) : 16'bz;

  // Capture SWD bus writes during the timing-tolerant memory phase.
  always @(posedge clk) begin
    if (phase2) begin
      if (ref_data !== 16'bz && !ref_readM) ref_mem[ref_address[7:0]] <= ref_data;
      if (dut_data !== 16'bz && !dut_readM) dut_mem[dut_address[7:0]] <= dut_data;
    end
  end

  task automatic chk;
    begin
      if (check_en && !phase2) begin
        samples = samples + 1;
        if ({ref_readM, ref_address, ref_num, ref_out} !== {dut_readM, dut_address, dut_num, dut_out}) begin
          if (errors < 10) $display("MISMATCH at %0t: ref=%b/%h/%0d/%h dut=%b/%h/%0d/%h",
            $time, ref_readM, ref_address, ref_num, ref_out,
            dut_readM, dut_address, dut_num, dut_out);
          errors = errors + 1;
        end
      end
    end
  endtask
  always @(posedge clk) begin #1; chk; end

  // Phase 2 is sequence-tolerant: memory-operation latency may differ between
  // correct CPUs, but the sequence of WWD results and the final memory state
  // must agree.
  always @(posedge clk) begin #1;
    if (phase2 && check_en) begin
      if (ref_out !== 16'bz) begin ref_outs[ref_cnt] = ref_out; ref_cnt = ref_cnt + 1; end
      if (dut_out !== 16'bz) begin dut_outs[dut_cnt] = dut_out; dut_cnt = dut_cnt + 1; end
    end
  end

  initial begin
    for (i = 0; i < 256; i = i + 1) begin
      mem[i] = 16'h0000;
      ref_mem[i] = 16'h0000;
      dut_mem[i] = 16'h0000;
    end
    mem[0]  = {OP_ADI, 2'd0, 2'd1, 8'd5};
    mem[1]  = {OP_ADI, 2'd0, 2'd2, 8'd3};
    mem[2]  = {OP_R, 2'd1, 2'd2, 2'd3, FN_ADD};
    mem[3]  = {OP_R, 2'd3, 2'd0, 2'd0, FN_WWD};
    mem[4]  = {OP_R, 2'd1, 2'd2, 2'd4, FN_SUB};
    mem[5]  = {OP_R, 2'd4, 2'd0, 2'd0, FN_WWD};
    mem[6]  = {OP_R, 2'd1, 2'd2, 2'd5, FN_AND};
    mem[7]  = {OP_R, 2'd5, 2'd0, 2'd0, FN_WWD};
    mem[8]  = {OP_R, 2'd1, 2'd2, 2'd6, FN_ORR};
    mem[9]  = {OP_R, 2'd6, 2'd0, 2'd0, FN_WWD};
    mem[10] = {OP_R, 2'd1, 2'd0, 2'd7, FN_NOT};
    mem[11] = {OP_R, 2'd7, 2'd0, 2'd0, FN_WWD};
    mem[12] = {OP_R, 2'd1, 2'd0, 2'd7, FN_TCP};
    mem[13] = {OP_R, 2'd7, 2'd0, 2'd0, FN_WWD};
    mem[14] = {OP_R, 2'd1, 2'd0, 2'd7, FN_SHL};
    mem[15] = {OP_R, 2'd7, 2'd0, 2'd0, FN_WWD};
    mem[16] = {OP_R, 2'd1, 2'd0, 2'd7, FN_SHR};
    mem[17] = {OP_R, 2'd7, 2'd0, 2'd0, FN_WWD};
    mem[18] = {OP_ADI, 2'd0, 2'd1, 8'd0};
    mem[19] = {OP_ADI, 2'd0, 2'd2, 8'd1};
    mem[20] = {OP_BNE, 2'd1, 2'd2, 8'd2};
    mem[21] = {OP_ADI, 2'd0, 2'd3, 8'h34};
    mem[22] = {OP_ADI, 2'd0, 2'd3, 8'hAA};
    mem[23] = {OP_R, 2'd3, 2'd0, 2'd0, FN_WWD};
    mem[24] = {OP_BEQ, 2'd1, 2'd1, 8'd2};
    mem[25] = {OP_ADI, 2'd0, 2'd4, 8'h55};
    mem[26] = {OP_ADI, 2'd0, 2'd4, 8'h66};
    mem[27] = {OP_R, 2'd4, 2'd0, 2'd0, FN_WWD};
    mem[28] = {OP_JAL, 12'd32};
    mem[29] = {OP_ADI, 2'd0, 2'd5, 8'h77};
    mem[30] = {OP_ADI, 2'd0, 2'd5, 8'h88};
    mem[31] = {OP_ADI, 2'd0, 2'd5, 8'h99};
    mem[32] = {OP_R, 2'd3, 2'd0, 2'd0, FN_WWD};
    mem[33] = {OP_ADI, 2'd0, 2'd6, 8'h0B};
    mem[34] = {OP_R, 2'd6, 2'd0, 2'd0, FN_WWD};
    mem[35] = {OP_R, 2'd0, 2'd0, 2'd0, FN_HLT};

    reset_n = 0; inputReady = 1;
    repeat (3) @(posedge clk);
    @(posedge clk); reset_n <= 1;
    @(posedge clk); check_en = 1;
    repeat (200) @(posedge clk);

    // Build the memory/runtime test program in both private memories.
    ref_mem[0]  = {OP_ADI, 2'd0, 2'd1, 8'h20};       // R1 = 0x20
    ref_mem[1]  = {OP_ADI, 2'd0, 2'd2, 8'h55};       // R2 = 0x55
    ref_mem[2]  = {4'd8, 2'd1, 2'd2, 8'h00};         // SWD [R1] = R2
    ref_mem[3]  = {OP_ADI, 2'd0, 2'd2, 8'h66};       // R2 = 0x66
    ref_mem[4]  = {4'd8, 2'd1, 2'd2, 8'h01};         // SWD [R1+1] = R2
    ref_mem[5]  = {4'd7, 2'd1, 2'd3, 8'h00};         // LWD R3 = [R1]
    ref_mem[6]  = {OP_R, 2'd3, 2'd0, 2'd0, FN_WWD};  // output 0x0055
    ref_mem[7]  = {4'd7, 2'd1, 2'd4, 8'h01};         // LWD R4 = [R1+1]
    ref_mem[8]  = {OP_R, 2'd4, 2'd0, 2'd0, FN_WWD};  // output 0x0066
    ref_mem[9]  = {OP_R, 2'd0, 2'd0, 2'd0, FN_HLT};
    for (i = 0; i < 10; i = i + 1) dut_mem[i] = ref_mem[i];

    @(posedge clk); phase2 <= 1; reset_n <= 0;
    repeat (4) @(posedge clk);
    @(posedge clk); reset_n <= 1;
    repeat (120) @(posedge clk);
    // Final architectural state must agree even though memory-op latency may differ.
    if (ref_num !== dut_num) begin
      $display("MISMATCH at end: num_inst ref=%0d dut=%0d", ref_num, dut_num);
      errors = errors + 1;
    end
    if (ref_cnt !== dut_cnt) begin
      $display("MISMATCH at end: output count ref=%0d dut=%0d", ref_cnt, dut_cnt);
      errors = errors + 1;
    end else begin
      for (i = 0; i < ref_cnt && i < 32; i = i + 1) begin
        if (ref_outs[i] !== dut_outs[i]) begin
          $display("MISMATCH at end: output[%0d] ref=%h dut=%h", i, ref_outs[i], dut_outs[i]);
          errors = errors + 1;
        end
      end
    end
    for (i = 0; i < 8; i = i + 1) begin
      if (ref_mem[32+i] !== dut_mem[32+i]) begin
        $display("MISMATCH at end: mem[%0d] ref=%h dut=%h", 32+i, ref_mem[32+i], dut_mem[32+i]);
        errors = errors + 1;
      end
    end
    $finish;
  end
  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
