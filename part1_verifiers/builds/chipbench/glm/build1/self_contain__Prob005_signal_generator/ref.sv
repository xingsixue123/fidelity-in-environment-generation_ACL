module RefModule(
    input  logic clk,
    input  logic rst_n,
    input  logic [1:0] wave_choice,
    output logic [4:0] wave
);
    logic down;
    logic [4:0] stage1;
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin wave <= 0; down <= 0; stage1 <= 0; end
        else begin
            stage1 <= wave;
            if (stage1 == 0) down <= 0;
            else if (stage1 == 20) down <= 1;
            if (!down && stage1 < 20) wave <= stage1 + 1;
            else if (down && stage1 > 0) wave <= stage1 - 1;
        end
    end
endmodule
