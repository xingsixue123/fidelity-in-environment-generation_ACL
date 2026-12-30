module RefModule(
    input clk,
    input rst_n,
    input [1:0] wave_choice,
    output reg [4:0] wave
);
    localparam SQ=2'd0, SAW=2'd1, TRI=2'd2;
    reg [1:0] prev_choice;
    reg [4:0] sq_cnt;
    reg tri_dir;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            wave <= 5'd0;
            prev_choice <= wave_choice;
            sq_cnt <= 5'd0;
            tri_dir <= 1'b0;
        end else begin
            case (wave_choice)
                SQ: begin
                    if (prev_choice != SQ) begin
                        sq_cnt <= 5'd0;
                    end else if (sq_cnt == 5'd9) begin
                        wave <= 5'd20;
                        sq_cnt <= 5'd10;
                    end else if (sq_cnt == 5'd19) begin
                        wave <= 5'd0;
                        sq_cnt <= 5'd0;
                    end else begin
                        sq_cnt <= sq_cnt + 1'b1;
                    end
                end
                SAW: begin
                    wave <= (wave >= 5'd20) ? 5'd0 : wave + 1'b1;
                end
                TRI: begin
                    if (prev_choice != TRI) begin
                        if (wave == 5'd0) begin
                            wave <= 5'd1;
                            tri_dir <= 1'b0;
                        end else begin
                            wave <= wave - 1'b1;
                            tri_dir <= 1'b1;
                        end
                    end else if (wave == 5'd0) begin
                        wave <= 5'd1;
                        tri_dir <= 1'b0;
                    end else if (wave == 5'd20) begin
                        wave <= 5'd19;
                        tri_dir <= 1'b1;
                    end else if (tri_dir) begin
                        wave <= wave - 1'b1;
                    end else begin
                        wave <= wave + 1'b1;
                    end
                end
                default: begin end
            endcase
            prev_choice <= wave_choice;
        end
    end
endmodule
