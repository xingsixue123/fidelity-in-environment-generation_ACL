module RefModule(
    input  wire clk,
    input  wire rst,
    input  wire d1,
    input  wire d2,
    input  wire sel,
    output reg  out1,
    output reg  out2,
    output reg  out3
);
    reg [9:0] amount;
    always @(posedge clk or negedge rst) begin
        if (!rst) begin
            amount <= 10'd0;
            out1 <= 1'b0; out2 <= 1'b0; out3 <= 1'b0;
        end else begin
            out1 <= 1'b0; out2 <= 1'b0; out3 <= 1'b0;
            if ((!sel && amount >= 10'd3) || (sel && amount >= 10'd5)) begin
                if (!sel) begin
                    out1 <= 1'b1;
                    out3 <= (amount > 10'd3);
                end else begin
                    out2 <= 1'b1;
                    out3 <= (amount > 10'd5);
                end
                amount <= 10'd0;
            end else if (d1) begin
                amount <= amount + 10'd1;
            end else if (d2) begin
                amount <= amount + 10'd2;
            end
        end
    end
endmodule
