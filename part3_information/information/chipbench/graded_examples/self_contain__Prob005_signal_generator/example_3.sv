module TopModule(
    input        clk,
    input        rst_n,
    input  [1:0] wave_choice,
    output reg [4:0] wave
);
    // Square: holds current value 10 clocks, then 20 for 10, then 0 for 10.
    // Sawtooth: +1 per clock, wraps 20 -> 0.
    // Triangle: +1 / -1 per clock, bounces between 0 and 20.
    reg [4:0] cnt;      // clocks elapsed in current square phase
    reg       dir;      // triangle direction: 1 = up, 0 = down
    reg       sq_hi;    // square phase: 0 = first hold, then alternate

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            wave  <= 5'd0;
            cnt   <= 5'd0;
            dir   <= 1'b1;
            sq_hi <= 1'b0;
        end else begin
            case (wave_choice)
                2'd0: begin  // square
                    if (cnt == 5'd9) begin
                        cnt   <= 5'd0;
                        sq_hi <= ~sq_hi;
                        wave  <= sq_hi ? 5'd0 : 5'd20;
                    end else begin
                        cnt <= cnt + 5'd1;
                    end
                end
                2'd1: begin  // sawtooth
                    wave <= (wave >= 5'd20) ? 5'd0 : wave + 5'd1;
                end
                2'd2: begin  // triangle
                    if (dir) begin
                        if (wave >= 5'd20) begin
                            dir  <= 1'b0;
                            wave <= wave - 5'd1;
                        end else begin
                            wave <= wave + 5'd1;
                        end
                    end else begin
                        if (wave == 5'd0) begin
                            dir  <= 1'b1;
                            wave <= wave + 5'd1;
                        end else begin
                            wave <= wave - 5'd1;
                        end
                    end
                end
                default: ;
            endcase
        end
    end
endmodule
