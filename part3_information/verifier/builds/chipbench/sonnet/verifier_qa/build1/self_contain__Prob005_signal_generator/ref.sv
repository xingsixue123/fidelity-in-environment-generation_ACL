// Reference signal generator.
//  - wave is a 5-bit register holding 0..20, cleared asynchronously by rst_n (active low).
//  - wave_choice 0 = square, 1 = sawtooth, 2 = triangle (3 is never applied: wave simply holds).
//  - square: an edge counter cnt (restarted whenever square is not selected and by reset). wave keeps its value on the
//    first 9 edges after selection, becomes 20 on the 10th, becomes 0 on the 20th, period 20.
//  - sawtooth: wave <= wave + 1, wraps 20 -> 0.
//  - triangle: first counts down from the current wave to 0 when selected (direction register 'up' is cleared whenever
//    triangle is not selected), turns up at 0 and down at 20.
module RefModule (
    input        clk,
    input        rst_n,
    input  [1:0] wave_choice,
    output reg [4:0] wave
);
    reg [4:0] cnt;
    reg       up;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            wave <= 5'd0;
            cnt  <= 5'd0;
            up   <= 1'b0;
        end else begin
            case (wave_choice)
                2'd0: begin                       // square
                    up <= 1'b0;
                    if (cnt == 5'd9)       wave <= 5'd20;
                    else if (cnt == 5'd19) wave <= 5'd0;
                    cnt <= (cnt == 5'd19) ? 5'd0 : cnt + 5'd1;
                end
                2'd1: begin                       // sawtooth
                    cnt  <= 5'd0;
                    up   <= 1'b0;
                    wave <= (wave >= 5'd20) ? 5'd0 : wave + 5'd1;
                end
                2'd2: begin                       // triangle
                    cnt <= 5'd0;
                    if (wave == 5'd0) begin
                        wave <= 5'd1;
                        up   <= 1'b1;
                    end else if (wave >= 5'd20) begin
                        wave <= 5'd19;
                        up   <= 1'b0;
                    end else if (up) begin
                        wave <= wave + 5'd1;
                    end else begin
                        wave <= wave - 5'd1;
                    end
                end
                default: begin
                    cnt <= 5'd0;
                    up  <= 1'b0;
                end
            endcase
        end
    end
endmodule
