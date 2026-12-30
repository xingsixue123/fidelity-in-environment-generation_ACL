module RefModule (
    input  wire clk,
    input  wire rst,
    input  wire d1,
    input  wire d2,
    input  wire sel,
    output reg  out1,
    output reg  out2,
    output reg  out3
);

    reg [2:0] amount;

    always @(*) begin
        out1 = 1'b0;
        out2 = 1'b0;
        out3 = 1'b0;
        if (rst) begin
            if (!sel) begin
                if (amount >= 3'd3) out1 = 1'b1;
                if (amount >  3'd3) out3 = 1'b1;
            end else begin
                if (amount >= 3'd5) out2 = 1'b1;
                if (amount >  3'd5) out3 = 1'b1;
            end
        end
    end

    always @(posedge clk or negedge rst) begin
        if (!rst) begin
            amount <= 3'd0;
        end else if (out1 || out2) begin
            amount <= 3'd0;
        end else if (d1) begin
            amount <= amount + 3'd1;
        end else if (d2) begin
            amount <= amount + 3'd2;
        end
    end

endmodule
