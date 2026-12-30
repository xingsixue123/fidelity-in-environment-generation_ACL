module RefModule (
    input      clk,
    input      rst,
    input      d1,
    input      d2,
    input      sel,
    output reg out1,
    output reg out2,
    output reg out3
);

    reg [2:0] amount;

    wire dispensing = (!sel && (amount >= 3'd3)) || (sel && (amount >= 3'd5));

    always @(posedge clk or negedge rst) begin
        if (!rst) begin
            amount <= 3'd0;
        end else if (dispensing) begin
            amount <= 3'd0;
        end else if (d1) begin
            amount <= amount + 3'd1;
        end else if (d2) begin
            amount <= amount + 3'd2;
        end
    end

    always @(*) begin
        if (!rst) begin
            out1 = 1'b0;
            out2 = 1'b0;
            out3 = 1'b0;
        end else if (!sel) begin
            out1 = (amount >= 3'd3);
            out2 = 1'b0;
            out3 = (amount > 3'd3);
        end else begin
            out1 = 1'b0;
            out2 = (amount >= 3'd5);
            out3 = (amount > 3'd5);
        end
    end

endmodule
