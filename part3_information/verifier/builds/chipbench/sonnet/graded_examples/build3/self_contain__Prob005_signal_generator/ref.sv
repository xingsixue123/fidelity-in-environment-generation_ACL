module RefModule(
  input            clk,
  input            rst_n,
  input      [1:0] wave_choice,
  output reg [4:0] wave
);
  localparam [4:0] TOP = 5'd20;

  reg [3:0] cnt;      // clocks spent in the current square level (0..9)
  reg       up;       // triangle direction (1 = rising)
  reg [1:0] prev;     // wave_choice seen at the previous edge
  reg       fresh;    // first edge after reset

  // a waveform is "newly selected" at the first edge after reset and whenever wave_choice differs
  // from the value at the previous edge; selecting restarts the square hold counter and
  // (re)decides the triangle direction from the current value of wave.
  reg       newsel;
  reg [3:0] cnt_n;
  reg       up_n;

  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      wave  <= 5'd0;
      cnt   <= 4'd0;
      up    <= 1'b1;
      prev  <= 2'd0;
      fresh <= 1'b1;
    end else begin
      fresh  <= 1'b0;
      prev   <= wave_choice;
      newsel = fresh | (wave_choice != prev);
      cnt_n  = newsel ? 4'd0 : cnt;
      up_n   = newsel ? (wave == 5'd0) : up;

      case (wave_choice)
        2'd0: begin                       // square: hold 10 clocks, then flip 0 <-> 20
          if (cnt_n == 4'd9) begin
            cnt  <= 4'd0;
            wave <= (wave == TOP) ? 5'd0 : TOP;
          end else begin
            cnt  <= cnt_n + 4'd1;
          end
        end
        2'd1: begin                       // sawtooth 0..20, wraps to 0
          wave <= (wave == TOP) ? 5'd0 : wave + 5'd1;
        end
        2'd2: begin                       // triangle 0..20..0, one step per clock
          if (up_n) begin
            if (wave == TOP) begin wave <= wave - 5'd1; up <= 1'b0; end
            else             begin wave <= wave + 5'd1; up <= 1'b1; end
          end else begin
            if (wave == 5'd0) begin wave <= wave + 5'd1; up <= 1'b1; end
            else              begin wave <= wave - 5'd1; up <= 1'b0; end
          end
        end
        default: ;                        // wave_choice = 3 is not specified (never driven)
      endcase
    end
  end
endmodule
