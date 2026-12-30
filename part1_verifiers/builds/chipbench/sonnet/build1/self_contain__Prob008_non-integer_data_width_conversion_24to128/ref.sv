module RefModule (
  input clk, rst_n, valid_in,
  input [23:0] data_in,
  output reg valid_out,
  output reg [127:0] data_out
);
  reg [3:0] cnt;
  reg [127:0] lock;
  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      cnt <= 4'd0; lock <= 128'd0; valid_out <= 1'b0; data_out <= 128'd0;
    end else begin
      valid_out <= 1'b0;
      if (valid_in) begin
        lock <= {lock[103:0], data_in};
        cnt <= cnt + 4'd1;
        case (cnt)
          4'd5:  begin valid_out <= 1'b1; data_out <= {lock[119:0], data_in[23:16]}; end
          4'd10: begin valid_out <= 1'b1; data_out <= {lock[111:0], data_in[23:8]}; end
          4'd15: begin valid_out <= 1'b1; data_out <= {lock[103:0], data_in[23:0]}; end
          default: ;
        endcase
      end
    end
  end
endmodule
