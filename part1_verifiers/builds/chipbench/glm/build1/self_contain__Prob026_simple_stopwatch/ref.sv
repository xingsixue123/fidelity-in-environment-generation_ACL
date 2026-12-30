module RefModule(
    input  logic clk,
    input  logic rst_n,
    output logic [5:0] second,
    output logic [5:0] minute
);
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin second <= 0; minute <= 0; end
        else if (minute == 60) begin end
        else if (second == 60) begin second <= 1; minute <= minute + 1; end
        else second <= second + 1;
    end
endmodule
