module RefModule (
  input clk, rst, signed_div_i,
  input [31:0] opdata1_i, opdata2_i,
  input start_i, annul_i,
  output reg [63:0] result_o,
  output reg ready_o
);
  localparam S_FREE = 2'b00, S_BYZERO = 2'b01, S_ON = 2'b10, S_END = 2'b11;
  wire [32:0] div_temp;
  reg [5:0] cnt;
  reg [64:0] dividend;
  reg [1:0] state;
  reg [31:0] divisor;
  reg [31:0] temp_op1, temp_op2;
  assign div_temp = {1'b0, dividend[63:32]} - {1'b0, divisor};
  always @(posedge clk) begin
    if (rst) begin
      state <= S_FREE; ready_o <= 1'b0; result_o <= 64'h0;
    end else begin
      case (state)
        S_FREE: begin
          if (start_i == 1'b1 && annul_i == 1'b0) begin
            if (opdata2_i == 32'h0) begin
              state <= S_BYZERO;
            end else begin
              state <= S_ON;
              cnt <= 6'd0;
              if (signed_div_i == 1'b1 && opdata1_i[31] == 1'b1) temp_op1 = ~opdata1_i + 1; else temp_op1 = opdata1_i;
              if (signed_div_i == 1'b1 && opdata2_i[31] == 1'b1) temp_op2 = ~opdata2_i + 1; else temp_op2 = opdata2_i;
              dividend <= 65'h0;
              dividend[32:1] <= temp_op1;
              divisor <= temp_op2;
            end
          end else begin
            ready_o <= 1'b0; result_o <= 64'h0;
          end
        end
        S_BYZERO: begin
          dividend <= 65'h0;
          state <= S_END;
        end
        S_ON: begin
          if (annul_i == 1'b0) begin
            if (cnt != 6'd32) begin
              if (div_temp[32] == 1'b1) dividend <= {dividend[63:0], 1'b0};
              else dividend <= {div_temp[31:0], dividend[31:0], 1'b1};
              cnt <= cnt + 1;
            end else begin
              if (signed_div_i == 1'b1 && (opdata1_i[31] ^ opdata2_i[31]) == 1'b1)
                dividend[31:0] <= (~dividend[31:0] + 1);
              if (signed_div_i == 1'b1 && (opdata1_i[31] ^ dividend[64]) == 1'b1)
                dividend[64:33] <= (~dividend[64:33] + 1);
              state <= S_END;
              cnt <= 6'd0;
            end
          end else begin
            state <= S_FREE;
          end
        end
        S_END: begin
          result_o <= {dividend[64:33], dividend[31:0]};
          ready_o <= 1'b1;
          if (start_i == 1'b0) begin
            state <= S_FREE; ready_o <= 1'b0; result_o <= 64'h0;
          end
        end
      endcase
    end
  end
endmodule
