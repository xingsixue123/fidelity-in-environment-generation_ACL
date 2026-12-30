module RefModule (
  input clk,
  input rst_n,
  input [1:0] wave_choice,
  output reg [4:0] wave
);
  reg [1:0] mode;
  reg [3:0] sq_cnt;
  reg tri_up;

  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      wave    <= 5'd0;
      mode    <= 2'd3;
      sq_cnt  <= 4'd0;
      tri_up  <= 1'b0;
    end else begin
      if (wave_choice != mode) begin
        mode <= wave_choice;
        case (wave_choice)
          2'd0: begin
            sq_cnt <= 4'd0;
          end
          2'd1: begin
            wave <= (wave == 5'd20) ? 5'd0 : (wave + 5'd1);
          end
          2'd2: begin
            if (wave == 5'd0) begin
              wave   <= 5'd1;
              tri_up <= 1'b1;
            end else begin
              wave   <= wave - 5'd1;
              tri_up <= 1'b0;
            end
          end
          default: begin
            wave <= 5'd0;
          end
        endcase
      end else begin
        case (mode)
          2'd0: begin
            if (sq_cnt == 4'd9) begin
              sq_cnt <= 4'd0;
              wave   <= (wave == 5'd0) ? 5'd20 : 5'd0;
            end else begin
              sq_cnt <= sq_cnt + 4'd1;
            end
          end
          2'd1: begin
            wave <= (wave >= 5'd20) ? 5'd0 : (wave + 5'd1);
          end
          2'd2: begin
            if (tri_up) begin
              if (wave >= 5'd20) begin
                wave   <= 5'd19;
                tri_up <= 1'b0;
              end else begin
                wave <= wave + 5'd1;
              end
            end else begin
              if (wave == 5'd0) begin
                wave   <= 5'd1;
                tri_up <= 1'b1;
              end else begin
                wave <= wave - 5'd1;
              end
            end
          end
          default: wave <= 5'd0;
        endcase
      end
    end
  end
endmodule
