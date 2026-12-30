module RefModule(input clk, input rst_n, input [1:0] wave_choice, output reg [4:0] wave);
reg [4:0] hold_count;
reg [1:0] prev_choice;
always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
        wave <= 5'd0; hold_count <= 5'd0; prev_choice <= 2'd0;
    end else begin
        case (wave_choice)
            2'd0: begin
                if (prev_choice != 2'd0) begin
                    hold_count <= 5'd0;
                end else if (hold_count == 5'd19) begin
                    hold_count <= 5'd0;
                    wave <= (wave == 5'd0) ? 5'd20 : 5'd0;
                end else begin
                    if (hold_count == 5'd9) wave <= (wave == 5'd0) ? 5'd20 : 5'd0;
                    hold_count <= hold_count + 1'b1;
                end
            end
            2'd1: wave <= (wave == 5'd20) ? 5'd0 : wave + 1'b1;
            default: wave <= (wave == 5'd0) ? 5'd1 : wave - 1'b1;
        endcase
        prev_choice <= wave_choice;
    end
end
endmodule
