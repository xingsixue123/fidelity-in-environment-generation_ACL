`timescale 1ns/1ps

module RefModule(
    input clk,
    input rst_n,
    input [1:0] wave_choice,
    output reg [4:0] wave
);
    reg [1:0] prev_choice;
    reg [4:0] square_cnt;
    reg tri_down;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            wave <= 5'd0;
            prev_choice <= 2'd0;
            square_cnt <= 5'd0;
            tri_down <= 1'b0;
        end else begin
            prev_choice <= wave_choice;
            if (wave_choice != prev_choice) begin
                case (wave_choice)
                    2'd0: begin
                        square_cnt <= 5'd0;
                    end
                    2'd1: begin
                        wave <= (wave >= 5'd20) ? 5'd0 : (wave + 5'd1);
                    end
                    2'd2: begin
                        if (wave == 5'd0) begin
                            tri_down <= 1'b0;
                            wave <= 5'd1;
                        end else begin
                            tri_down <= 1'b1;
                            wave <= wave - 5'd1;
                        end
                    end
                    default: begin end
                endcase
            end else begin
                case (wave_choice)
                    2'd0: begin
                        if (square_cnt == 5'd9) begin
                            wave <= 5'd20;
                            square_cnt <= 5'd10;
                        end else if (square_cnt == 5'd19) begin
                            wave <= 5'd0;
                            square_cnt <= 5'd0;
                        end else begin
                            square_cnt <= square_cnt + 5'd1;
                        end
                    end
                    2'd1: begin
                        wave <= (wave >= 5'd20) ? 5'd0 : (wave + 5'd1);
                    end
                    2'd2: begin
                        if (tri_down) begin
                            if (wave == 5'd0) begin
                                tri_down <= 1'b0;
                                wave <= 5'd1;
                            end else begin
                                wave <= wave - 5'd1;
                            end
                        end else begin
                            if (wave >= 5'd20) begin
                                tri_down <= 1'b1;
                                wave <= 5'd19;
                            end else begin
                                wave <= wave + 5'd1;
                            end
                        end
                    end
                    default: begin end
                endcase
            end
        end
    end
endmodule
