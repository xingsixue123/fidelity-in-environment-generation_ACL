module RefModule (
  input clk, rst_n,
  input [1:0] wave_choice,
  output reg [4:0] wave
);
  reg [3:0] cnt;      // half period counter of the square wave
  reg down;           // direction of the triangle wave (1 = counting down)
  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      wave <= 5'd0; cnt <= 4'd0; down <= 1'b1;
    end else begin
      case (wave_choice)
        2'd0: begin
          down <= 1'b1;
          if (cnt == 4'd9) begin
            cnt <= 4'd0;
            wave <= (wave == 5'd20) ? 5'd0 : 5'd20;
          end else cnt <= cnt + 4'd1;
        end
        2'd1: begin
          cnt <= 4'd0; down <= 1'b1;
          wave <= (wave == 5'd20) ? 5'd0 : wave + 5'd1;
        end
        default: begin
          cnt <= 4'd0;
          if (down) begin
            if (wave == 5'd0) begin down <= 1'b0; wave <= 5'd1; end
            else wave <= wave - 5'd1;
          end else begin
            if (wave == 5'd20) begin down <= 1'b1; wave <= 5'd19; end
            else wave <= wave + 5'd1;
          end
        end
      endcase
    end
  end
endmodule

// Alternative reading of "wave first keeps its current value for 10 clocks": the first square half period lasts 10 clock edges
// (E1..E10 keep the value, the change happens at E11). Later half periods are 10 clocks in both readings.
module Ref_siggen_b (
  input clk, rst_n,
  input [1:0] wave_choice,
  output reg [4:0] wave
);
  reg [3:0] cnt;
  reg down, first;
  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      wave <= 5'd0; cnt <= 4'd0; down <= 1'b1; first <= 1'b1;
    end else begin
      case (wave_choice)
        2'd0: begin
          down <= 1'b1;
          if (cnt == (first ? 4'd10 : 4'd9)) begin
            cnt <= 4'd0; first <= 1'b0;
            wave <= (wave == 5'd20) ? 5'd0 : 5'd20;
          end else cnt <= cnt + 4'd1;
        end
        2'd1: begin
          cnt <= 4'd0; down <= 1'b1; first <= 1'b1;
          wave <= (wave == 5'd20) ? 5'd0 : wave + 5'd1;
        end
        default: begin
          cnt <= 4'd0; first <= 1'b1;
          if (down) begin
            if (wave == 5'd0) begin down <= 1'b0; wave <= 5'd1; end
            else wave <= wave - 5'd1;
          end else begin
            if (wave == 5'd20) begin down <= 1'b1; wave <= 5'd19; end
            else wave <= wave + 5'd1;
          end
        end
      endcase
    end
  end
endmodule
