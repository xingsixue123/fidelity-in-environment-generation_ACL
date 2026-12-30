`timescale 1 ps/1 ps
// Reference: square / sawtooth / triangle generator, wave in 0..20.
//  square (0)  : counter cnt restarts whenever another wave is selected; wave holds while
//                cnt=0..8, becomes 20 at the edge with cnt==9, 0 at the edge with cnt==19.
//  sawtooth (1): wave <= (wave==20) ? 0 : wave+1
//  triangle (2): direction register (reset to "down" whenever triangle is not selected):
//                down: wave==0 -> 1 and go up, else wave-1; up: wave==20 -> 19 and go down, else wave+1
//  wave_choice=3 is unspecified (wave holds here; never applied by the testbench).
//  Asynchronous active-low reset: wave=0.
module RefModule (
    input  wire       clk,
    input  wire       rst_n,
    input  wire [1:0] wave_choice,
    output reg  [4:0] wave
);
    reg [4:0] cnt;
    reg       up;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            wave <= 5'd0; cnt <= 5'd0; up <= 1'b0;
        end else begin
            cnt <= (wave_choice == 2'd0) ? ((cnt == 5'd19) ? 5'd0 : cnt + 5'd1) : 5'd0;
            if (wave_choice != 2'd2) up <= 1'b0;
            case (wave_choice)
                2'd0: begin
                    if (cnt == 5'd9)       wave <= 5'd20;
                    else if (cnt == 5'd19) wave <= 5'd0;
                end
                2'd1: wave <= (wave >= 5'd20) ? 5'd0 : wave + 5'd1;
                2'd2: begin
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
