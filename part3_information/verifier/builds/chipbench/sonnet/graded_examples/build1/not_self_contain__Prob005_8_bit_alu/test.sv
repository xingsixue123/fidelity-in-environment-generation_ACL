`timescale 1ns/1ps
`default_nettype wire
module tb;
  reg  [7:0] in_A, in_B;
  reg  [1:0] in_operation;
  wire [7:0] out_c_ref, out_c_dut;

  RefModule u_ref (.in_A(in_A), .in_B(in_B), .in_operation(in_operation), .out_c(out_c_ref));
  TopModule u_dut (.in_A(in_A), .in_B(in_B), .in_operation(in_operation), .out_c(out_c_dut));

  integer errors = 0, samples = 0;
  reg chk_en = 0;
  task automatic compare;
    if (chk_en) begin
      samples++;
      if (out_c_ref !== out_c_dut) begin
        errors++;
        if (errors <= 10) $display("MISMATCH t=%0t op=%b A=%h B=%h ref=%h dut=%h", $time, in_operation, in_A, in_B, out_c_ref, out_c_dut);
      end
    end
  endtask

  // purely combinational: sample 3 ns after every input change and again just before the next change
  task automatic apply(input [7:0] a, input [7:0] b, input [1:0] op);
    begin
      in_A = a; in_B = b; in_operation = op;
      #3 compare;
      #6 compare;
      #1;
    end
  endtask

  reg [7:0] sp [0:15];
  initial begin
    sp[0]=8'h00; sp[1]=8'h01; sp[2]=8'h02; sp[3]=8'h7F; sp[4]=8'h80; sp[5]=8'h81; sp[6]=8'hFE; sp[7]=8'hFF;
    sp[8]=8'h55; sp[9]=8'hAA; sp[10]=8'h0F; sp[11]=8'hF0; sp[12]=8'h40; sp[13]=8'hC0; sp[14]=8'h3C; sp[15]=8'hC3;
    in_A = 0; in_B = 0; in_operation = 0;
    #1 chk_en = 1;
    // documented examples
    apply(8'b10101100, 8'b00111010, 2'b00);
    apply(8'b10101100, 8'b00111010, 2'b01);
    apply(8'b10101100, 8'b00111010, 2'b10);
    apply(8'b10101100, 8'b00111010, 2'b11);
    // special operand pairs x every opcode, in every opcode-transition order
    for (int i = 0; i < 16; i++)
      for (int j = 0; j < 16; j++)
        for (int o = 0; o < 4; o++) begin
          apply(sp[i], sp[j], o[1:0]);
          apply(sp[i], sp[j], ~o[1:0]);
        end
    // fully exhaustive: all 2^18 combinations of (opcode, A, B); B fastest, A next, opcode slowest
    for (int o = 0; o < 4; o++)
      for (int a = 0; a < 256; a++)
        for (int b = 0; b < 256; b++)
          apply(a[7:0], b[7:0], o[1:0]);
    // random transitions (all inputs change at once, including opcode)
    for (int k = 0; k < 20000; k++) apply($urandom, $urandom, $urandom);
    // single-bit walks (carry chains / bit independence)
    for (int o = 0; o < 4; o++)
      for (int i = 0; i < 8; i++) begin
        apply(8'hFF, 8'h01 << i, o[1:0]); apply(8'h01 << i, 8'hFF, o[1:0]);
        apply(8'h00, 8'h01 << i, o[1:0]); apply(8'h01 << i, 8'h00, o[1:0]);
        apply(8'hFF, ~(8'h01 << i), o[1:0]); apply(~(8'h01 << i), 8'hFF, o[1:0]);
      end
    $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
  initial begin #50_000_000; $display("TIMEOUT"); $finish; end
endmodule
