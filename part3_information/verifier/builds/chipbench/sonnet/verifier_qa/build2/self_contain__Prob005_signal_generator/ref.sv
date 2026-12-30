module RefModule (
    input        clk,
    input        rst_n,
    input  [1:0] wave_choice,
    output reg [4:0] wave
);
  reg [4:0] cnt;    // square wave: clock edges since square was selected (0..19)
  reg       up;     // triangle wave direction (1 = counting up)

  // direction used by the triangle wave at this edge
  wire tri_up = (wave == 5'd0)  ? 1'b1 :
                (wave == 5'd20) ? 1'b0 : up;

  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      wave <= 5'd0;
      cnt  <= 5'd0;
      up   <= 1'b0;
    end else begin
      case (wave_choice)
        2'd0: begin                                  // square
          up <= 1'b0;
          if (cnt == 5'd19) begin
            cnt  <= 5'd0;
            wave <= 5'd0;
          end else begin
            cnt <= cnt + 5'd1;
            if (cnt == 5'd9) wave <= 5'd20;
          end
        end
        2'd1: begin                                  // sawtooth
          cnt  <= 5'd0;
          up   <= 1'b0;
          wave <= (wave == 5'd20) ? 5'd0 : wave + 5'd1;
        end
        2'd2: begin                                  // triangle
          cnt  <= 5'd0;
          up   <= tri_up;
          wave <= tri_up ? wave + 5'd1 : wave - 5'd1;
        end
        default: begin                               // 3 is never applied
          cnt  <= 5'd0;
          up   <= 1'b0;
        end
      endcase
    end
  end
endmodule
