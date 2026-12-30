// Reference: square / sawtooth / triangle generator (values 0..20), asynchronous active-low reset.
// square  : a counter (cleared whenever another wave is selected) runs 0..19; wave <= 20 when it is 9,
//           wave <= 0 when it is 19 -> current value kept for 10 clocks after selection, then 20/0.
// sawtooth: wave <= (wave == 20) ? 0 : wave + 1.
// triangle: direction is "down" on selection (cleared whenever another wave is selected);
//           down: 0 -> turn up (next 1), else -1; up: 20 -> turn down (next 19), else +1.
// wave_choice = 3 is not specified (never driven by the testbench); the reference outputs X then.
module RefModule (
    input            clk,
    input            rst_n,
    input      [1:0] wave_choice,
    output reg [4:0] wave
);
    reg [4:0] cnt;
    reg       up;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            wave <= 5'd0; cnt <= 5'd0; up <= 1'b0;
        end else begin
            case (wave_choice)
                2'd0: begin
                    up <= 1'b0;
                    if (cnt == 5'd9)       begin wave <= 5'd20; cnt <= cnt + 5'd1; end
                    else if (cnt == 5'd19) begin wave <= 5'd0;  cnt <= 5'd0; end
                    else cnt <= cnt + 5'd1;
                end
                2'd1: begin
                    cnt <= 5'd0; up <= 1'b0;
                    wave <= (wave >= 5'd20) ? 5'd0 : wave + 5'd1;
                end
                2'd2: begin
                    cnt <= 5'd0;
                    if (up) begin
                        if (wave >= 5'd20) begin wave <= 5'd19; up <= 1'b0; end
                        else wave <= wave + 5'd1;
                    end else begin
                        if (wave == 5'd0) begin wave <= 5'd1; up <= 1'b1; end
                        else wave <= wave - 5'd1;
                    end
                end
                default: begin wave <= 5'bx; cnt <= 5'bx; up <= 1'bx; end
            endcase
        end
    end
endmodule
