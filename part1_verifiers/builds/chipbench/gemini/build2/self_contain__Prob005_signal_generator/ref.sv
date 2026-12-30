module RefModule (
    input            clk,
    input            rst_n,
    input      [1:0] wave_choice,
    output reg [4:0] wave
);

    reg [4:0] cnt;
    reg       flag;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            wave <= 5'd0;
            cnt  <= 5'd0;
            flag <= 1'b0;
        end else begin
            case (wave_choice)
                2'd0: begin
                    flag <= 1'b0;
                    if (cnt == 5'd9) begin
                        wave <= 5'd20;
                        cnt  <= cnt + 5'd1;
                    end else if (cnt == 5'd19) begin
                        wave <= 5'd0;
                        cnt  <= 5'd0;
                    end else begin
                        wave <= wave;
                        cnt  <= cnt + 5'd1;
                    end
                end

                2'd1: begin
                    cnt  <= 5'd0;
                    flag <= 1'b0;
                    if (wave == 5'd20)
                        wave <= 5'd0;
                    else
                        wave <= wave + 5'd1;
                end

                2'd2: begin
                    cnt <= 5'd0;
                    if (wave == 5'd0) begin
                        wave <= 5'd1;
                        flag <= 1'b1;
                    end else if (wave == 5'd20) begin
                        wave <= 5'd19;
                        flag <= 1'b0;
                    end else if (flag == 1'b1) begin
                        wave <= wave + 5'd1;
                    end else begin
                        wave <= wave - 5'd1;
                    end
                end

                default: begin
                    cnt  <= 5'd0;
                    flag <= 1'b0;
                    wave <= 5'd0;
                end
            endcase
        end
    end

endmodule
