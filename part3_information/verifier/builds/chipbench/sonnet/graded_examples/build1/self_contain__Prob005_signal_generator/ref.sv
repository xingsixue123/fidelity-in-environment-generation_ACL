`timescale 1ns/1ps
`default_nettype wire
module RefModule (
    input        clk,
    input        rst_n,
    input  [1:0] wave_choice,
    output reg [4:0] wave
);
    // wave_choice: 0 = square, 1 = sawtooth, 2 = triangle (3 is unspecified: wave simply holds)
    reg [1:0] prev_sel;   // wave_choice seen at the previous clock edge (detects "newly selected")
    reg [3:0] hold;       // square: clocks already spent in the current 10-clock phase
    reg       up;         // triangle: 1 = counting up

    wire       newsel   = (wave_choice != prev_sel);
    wire [3:0] hold_now = newsel ? 4'd0 : hold;               // selecting square starts a fresh 10-clock hold
    wire       up_now   = newsel ? (wave == 5'd0) : up;        // selecting triangle: count down to 0 first (up only if already 0)

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            wave     <= 5'd0;
            prev_sel <= 2'd0;
            hold     <= 4'd0;
            up       <= 1'b1;
        end else begin
            prev_sel <= wave_choice;
            hold     <= (hold_now == 4'd9) ? 4'd0 : hold_now + 4'd1;
            case (wave_choice)
                2'd0: begin      // square: keep the value for 10 clocks, then alternate 20 / 0 every 10 clocks
                    if (hold_now == 4'd9) wave <= (wave == 5'd20) ? 5'd0 : 5'd20;
                end
                2'd1: begin      // sawtooth 0..20, wrap to 0
                    wave <= (wave == 5'd20) ? 5'd0 : wave + 5'd1;
                end
                2'd2: begin      // triangle 0..20..0, one step per clock
                    if (up_now) begin
                        if (wave == 5'd20) begin wave <= 5'd19; up <= 1'b0; end
                        else               begin wave <= wave + 5'd1; up <= 1'b1; end
                    end else begin
                        if (wave == 5'd0)  begin wave <= 5'd1; up <= 1'b1; end
                        else               begin wave <= wave - 5'd1; up <= 1'b0; end
                    end
                end
                default: ;
            endcase
        end
    end
endmodule
