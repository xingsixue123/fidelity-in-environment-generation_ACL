// Reference model: waveform generator, wave in 0..20.
//  square   (0): a counter restarts whenever square is (re)selected; wave holds its value for the
//                first 9 edges, becomes 20 at the 10th edge, 0 at the 20th, 20 at the 30th, ...
//  sawtooth (1): wave <= (wave == 20) ? 0 : wave + 1
//  triangle (2): direction is "down" whenever triangle is (re)selected; down: 0 -> 1 (turn up),
//                else wave-1; up: 20 -> 19 (turn down), else wave+1.
//  wave_choice 3 is not specified (never applied by the testbench). Async active-low reset -> 0.
module RefModule (
    input            clk,
    input            rst_n,
    input      [1:0] wave_choice,
    output reg [4:0] wave
);
    reg [4:0] sq_cnt;
    reg       down;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            wave   <= 5'd0;
            sq_cnt <= 5'd0;
            down   <= 1'b1;
        end else begin
            sq_cnt <= (wave_choice != 2'd0) ? 5'd0 : (sq_cnt == 5'd19) ? 5'd0 : sq_cnt + 5'd1;
            if (wave_choice != 2'd2) down <= 1'b1;
            case (wave_choice)
                2'd0: begin
                    if (sq_cnt == 5'd9)       wave <= 5'd20;
                    else if (sq_cnt == 5'd19) wave <= 5'd0;
                end
                2'd1: wave <= (wave == 5'd20) ? 5'd0 : wave + 5'd1;
                2'd2: begin
                    if (down) begin
                        if (wave == 5'd0) begin wave <= 5'd1; down <= 1'b0; end
                        else wave <= wave - 5'd1;
                    end else begin
                        if (wave == 5'd20) begin wave <= 5'd19; down <= 1'b1; end
                        else wave <= wave + 5'd1;
                    end
                end
                default: wave <= 5'bxxxxx;
            endcase
        end
    end
endmodule
