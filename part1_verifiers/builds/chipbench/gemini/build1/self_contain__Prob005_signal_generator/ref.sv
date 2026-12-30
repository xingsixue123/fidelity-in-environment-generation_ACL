module RefModule (
    input  logic       clk,
    input  logic       rst_n,
    input  logic [1:0] wave_choice,
    output logic [4:0] wave
);
    logic [4:0] cnt;
    logic       dir; // 0: down, 1: up

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            wave <= 5'd0;
            cnt  <= 5'd0;
            dir  <= 1'b0;
        end else begin
            case (wave_choice)
                2'd0: begin // Square wave
                    dir <= 1'b0;
                    if (cnt == 5'd9) begin
                        wave <= 5'd20;
                        cnt  <= cnt + 5'd1;
                    end else if (cnt == 5'd19) begin
                        wave <= 5'd0;
                        cnt  <= 5'd0;
                    end else begin
                        cnt  <= cnt + 5'd1;
                    end
                end
                2'd1: begin // Sawtooth wave
                    cnt <= 5'd0;
                    dir <= 1'b0;
                    if (wave == 5'd20)
                        wave <= 5'd0;
                    else
                        wave <= wave + 5'd1;
                end
                2'd2: begin // Triangular wave
                    cnt <= 5'd0;
                    if (wave == 5'd0) begin
                        wave <= 5'd1;
                        dir  <= 1'b1;
                    end else if (wave == 5'd20) begin
                        wave <= 5'd19;
                        dir  <= 1'b0;
                    end else if (dir) begin
                        wave <= wave + 5'd1;
                    end else begin
                        wave <= wave - 5'd1;
                    end
                end
                default: begin
                    cnt <= 5'd0;
                    dir <= 1'b0;
                end
            endcase
        end
    end
endmodule
