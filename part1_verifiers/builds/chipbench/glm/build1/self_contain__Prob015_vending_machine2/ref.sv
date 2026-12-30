module RefModule(
    input  logic clk,
    input  logic rst,
    input  logic d1,
    input  logic d2,
    input  logic sel,
    output logic out1,
    output logic out2,
    output logic out3
);
    logic [3:0] amount;
    logic [3:0] present;
    logic sale1, sale2, change;
    always_ff @(posedge clk or negedge rst) begin
        if (!rst) amount <= 0;
        else if (sale1 || sale2) amount <= 0;
        else amount <= amount + ((d1 && !d2) ? 4'd1 : (d2 ? 4'd2 : 4'd0));
    end
    always_comb begin
        present = amount;
        sale1 = (!sel) && present >= 4'd3;
        sale2 = (sel) && present >= 4'd5;
        change = (sale1 && present > 4'd3) || (sale2 && present > 4'd5);
    end
    always_ff @(posedge clk or negedge rst) begin
        if (!rst) begin out1 <= 0; out2 <= 0; out3 <= 0; end
        else begin out1 <= sale1; out2 <= sale2; out3 <= change; end
    end
endmodule
