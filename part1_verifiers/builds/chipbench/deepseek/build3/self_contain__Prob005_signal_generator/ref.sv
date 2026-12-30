module RefModule(
    input  wire       clk,
    input  wire       rst_n,
    input  wire [1:0] wave_choice,
    output reg  [4:0] wave
);
    reg [1:0] prev_choice;
    reg [3:0] sq_cnt;
    reg [1:0] sq_phase;
    reg       tri_up;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            wave <= 5'd0;
            prev_choice <= 2'd0;
            sq_cnt <= 4'd0;
            sq_phase <= 2'd0;
            tri_up <= 1'b0;
        end else begin
            prev_choice <= wave_choice;
            case (wave_choice)
                2'd0: begin
                    if (prev_choice != 2'd0) begin
                        sq_cnt <= 4'd0;
                        sq_phase <= 2'd0;
                    end else begin
                        case (sq_phase)
                            2'd0: begin
                                if (sq_cnt == 4'd9) begin
                                    wave <= 5'd20;
                                    sq_cnt <= 4'd0;
                                    sq_phase <= 2'd1;
                                end else sq_cnt <= sq_cnt + 4'd1;
                            end
                            2'd1: begin
                                if (sq_cnt == 4'd9) begin
                                    wave <= 5'd0;
                                    sq_cnt <= 4'd0;
                                    sq_phase <= 2'd2;
                                end else sq_cnt <= sq_cnt + 4'd1;
                            end
                            default: begin
                                if (sq_cnt == 4'd9) begin
                                    wave <= 5'd20;
                                    sq_cnt <= 4'd0;
                                    sq_phase <= 2'd1;
                                end else sq_cnt <= sq_cnt + 4'd1;
                            end
                        endcase
                    end
                end
                2'd1: begin
                    wave <= (wave >= 5'd20) ? 5'd0 : wave + 5'd1;
                end
                default: begin
                    if (prev_choice != 2'd2) begin
                        if (wave == 5'd0) begin tri_up <= 1'b1; wave <= 5'd1; end
                        else begin tri_up <= 1'b0; wave <= wave - 5'd1; end
                    end else if (tri_up) begin
                        if (wave >= 5'd20) begin tri_up <= 1'b0; wave <= 5'd19; end
                        else wave <= wave + 5'd1;
                    end else begin
                        if (wave == 5'd0) begin tri_up <= 1'b1; wave <= 5'd1; end
                        else wave <= wave - 5'd1;
                    end
                end
            endcase
        end
    end
endmodule
