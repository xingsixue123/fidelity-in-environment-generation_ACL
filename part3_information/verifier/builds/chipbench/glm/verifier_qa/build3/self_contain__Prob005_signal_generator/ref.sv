module RefModule(input clk, rst_n, input logic [1:0] wave_choice, output logic [4:0] wave);
    logic [4:0] count;
    logic down;
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin wave <= 0; count <= 0; down <= 0; end
        else case (wave_choice)
            0: begin
                if (count == 5'd19) begin wave <= 0; count <= 0; end
                else begin
                    if (count == 5'd9) wave <= 5'd20;
                    count <= count + 1;
                end
            end
            1: begin
                wave <= (wave == 5'd20) ? 0 : wave + 1;
                down <= 0;
            end
            2: begin
                if (!down) begin
                    wave <= wave + 1;
                    if (wave == 5'd20) begin wave <= 5'd19; down <= 1; end
                end else begin
                    wave <= wave - 1;
                    if (wave == 0) begin wave <= 0; down <= 0; end
                end
            end
        endcase
    end
endmodule
