module RefModule (
  input clk,
  input rst_n,
  input valid_in,
  input [23:0] data_in,
  output reg valid_out,
  output reg [127:0] data_out
);
  reg [23:0] words [0:15];
  reg [3:0] cnt;
  reg [127:0] formed;
  integer i;

  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      valid_out <= 1'b0;
      data_out  <= 128'd0;
      cnt       <= 4'd0;
      for (i = 0; i < 16; i = i + 1)
        words[i] <= 24'd0;
    end else begin
      valid_out <= 1'b0;
      if (valid_in) begin
        words[cnt] <= data_in;
        if (cnt == 4'd5) begin
          formed = {words[0], words[1], words[2], words[3], words[4], data_in[23:16]};
          data_out <= formed;
          valid_out <= 1'b1;
          cnt <= 4'd6;
        end else if (cnt == 4'd10) begin
          formed = {words[5][15:0], words[6], words[7], words[8], words[9], data_in[23:8]};
          data_out <= formed;
          valid_out <= 1'b1;
          cnt <= 4'd11;
        end else if (cnt == 4'd15) begin
          formed = {words[10][7:0], words[11], words[12], words[13], words[14], data_in};
          data_out <= formed;
          valid_out <= 1'b1;
          cnt <= 4'd0;
        end else begin
          cnt <= cnt + 4'd1;
        end
      end
    end
  end
endmodule
