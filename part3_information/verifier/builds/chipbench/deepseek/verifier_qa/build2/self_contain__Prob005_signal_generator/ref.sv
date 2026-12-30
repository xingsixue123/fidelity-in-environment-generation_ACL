module RefModule (
    input  wire       clk,
    input  wire       rst_n,
    input  wire [1:0] wave_choice,
    output reg  [5:0] wave
);
    reg [1:0] prev_choice;
    reg [4:0] sq_age;
    reg [5:0] sq_hold;
    reg tri_dir;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            wave <= 6'd0;
            prev_choice <= 2'd0;
            sq_age <= 5'd0;
            sq_hold <= 6'd0;
            tri_dir <= 1'b1;
        end else begin
            prev_choice <= wave_choice;
            case (wave_choice)
                2'd0: begin
                    if (prev_choice != 2'd0) begin
                        sq_hold <= wave;
                        sq_age <= 5'd1;
                    end else if (sq_age < 5'd9) begin
                        wave <= sq_hold;
                        sq_age <= sq_age + 5'd1;
                    end else if (sq_age < 5'd19) begin
                        wave <= 6'd20;
                        sq_age <= sq_age + 5'd1;
                    end else begin
                        wave <= 6'd0;
                        sq_age <= (sq_age == 5'd28) ? 5'd9 : sq_age + 5'd1;
                    end
                end
                2'd1: begin
                    wave <= (wave == 6'd20) ? 6'd0 : wave + 6'd1;
                end
                2'd2: begin
                    if (prev_choice != 2'd2) begin
                        if (wave == 6'd0) begin
                            wave <= 6'd1;
                            tri_dir <= 1'b1;
                        end else begin
                            wave <= wave - 6'd1;
                            tri_dir <= 1'b0;
                        end
                    end else if (tri_dir) begin
                        if (wave >= 6'd20) begin
                            wave <= 6'd19;
                            tri_dir <= 1'b0;
                        end else
                            wave <= wave + 6'd1;
                    end else begin
                        if (wave == 6'd0) begin
                            wave <= 6'd1;
                            tri_dir <= 1'b1;
                        end else
                            wave <= wave - 6'd1;
                    end
                end
                default: wave <= wave;
            endcase
        end
    end
endmodule
