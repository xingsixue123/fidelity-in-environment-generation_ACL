module RefModule (
    input  wire       clk,
    input  wire       rst_n,
    input  wire [1:0] wave_choice,
    output reg  [4:0] wave
);
    reg [3:0] cnt;     // square wave: clocks since selection / last toggle
    reg       up;      // triangle wave direction (1 = counting up); cleared whenever triangle is not selected

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            wave <= 5'd0;
            cnt  <= 4'd0;
            up   <= 1'b0;
        end else begin
            case (wave_choice)
                2'd0: begin                                  // square: hold 10 clocks, then toggle 20 / 0
                    up <= 1'b0;
                    if (cnt == 4'd9) begin
                        cnt  <= 4'd0;
                        wave <= (wave == 5'd0) ? 5'd20 : 5'd0;
                    end else begin
                        cnt  <= cnt + 4'd1;
                    end
                end
                2'd1: begin                                  // sawtooth: +1 per clock, 20 -> 0
                    cnt  <= 4'd0;
                    up   <= 1'b0;
                    wave <= (wave >= 5'd20) ? 5'd0 : wave + 5'd1;
                end
                2'd2: begin                                  // triangle: first counts down to 0 after selection
                    cnt <= 4'd0;
                    if (up) begin
                        if (wave >= 5'd20) begin
                            wave <= 5'd19;
                            up   <= 1'b0;
                        end else begin
                            wave <= wave + 5'd1;
                        end
                    end else begin
                        if (wave == 5'd0) begin
                            wave <= 5'd1;
                            up   <= 1'b1;
                        end else begin
                            wave <= wave - 5'd1;
                        end
                    end
                end
                default: begin                               // not specified; never exercised
                    cnt <= 4'd0;
                    up  <= 1'b0;
                end
            endcase
        end
    end
endmodule
