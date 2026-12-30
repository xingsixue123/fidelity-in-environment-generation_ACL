module TopModule(input clk, input rst_n, input [1:0] wave_choice, output reg [4:0] wave);
  reg [4:0] cnt;
  reg up;
  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin wave <= 0; cnt <= 0; up <= 0; end
    else begin
      if (wave_choice != 2'd2) up <= 1'b0;
      case (wave_choice)
        2'd0: begin
          if (cnt == 5'd19) begin cnt <= 0; wave <= 5'd0; end
          else begin
            cnt <= cnt + 1;
            if (cnt == 5'd9) wave <= 5'd20;
          end
        end
        2'd1: wave <= (wave >= 5'd20) ? 5'd0 : wave + 1;
        2'd2: begin
          if (wave == 5'd0) begin wave <= 5'd1; up <= 1'b1; end
          else if (wave >= 5'd20) begin wave <= 5'd19; up <= 1'b0; end
          else if (up) wave <= wave + 1;
          else wave <= wave - 1;
        end
        default: ;
      endcase
    end
  end
endmodule
