module RefModule (
    input        clk,
    input        rst_n,
    input  [1:0] wave_choice,
    output reg [4:0] wave
);
    // wave takes the integer values 0..20.
    //  square  (0): the square-phase counter restarts whenever square is not selected; on the 10th rising edge
    //               with square selected wave becomes 20, on the 20th edge 0, then the period (20) repeats.
    //               Before the 10th edge wave keeps its current value.
    //  sawtooth(1): wave <= wave + 1, wrapping 20 -> 0, continuing from the current value.
    //  triangle(2): when selected it first counts down from the current value to 0 (a value of 0 counts up at once),
    //               then 0..20..0 with one step per clock.
    //  wave_choice == 3 is never applied (out of scope).
    reg [4:0] cnt;
    reg       up;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            wave <= 5'd0;
            cnt  <= 5'd0;
            up   <= 1'b0;
        end else begin
            case (wave_choice)
                2'd0: begin
                    up <= 1'b0;
                    if (cnt == 5'd19) cnt <= 5'd0; else cnt <= cnt + 5'd1;
                    if (cnt == 5'd9)       wave <= 5'd20;
                    else if (cnt == 5'd19) wave <= 5'd0;
                end
                2'd1: begin
                    cnt <= 5'd0;
                    up  <= 1'b0;
                    wave <= (wave >= 5'd20) ? 5'd0 : wave + 5'd1;
                end
                2'd2: begin
                    cnt <= 5'd0;
                    if (!up) begin
                        if (wave == 5'd0) begin wave <= 5'd1; up <= 1'b1; end
                        else wave <= wave - 5'd1;
                    end else begin
                        if (wave >= 5'd20) begin wave <= 5'd19; up <= 1'b0; end
                        else wave <= wave + 5'd1;
                    end
                end
                default: ;
            endcase
        end
    end
endmodule
