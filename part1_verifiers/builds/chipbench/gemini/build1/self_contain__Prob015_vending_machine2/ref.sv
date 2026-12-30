module RefModule (
    input  logic clk,
    input  logic rst,
    input  logic d1,
    input  logic d2,
    input  logic sel,
    output reg   out1,
    output reg   out2,
    output reg   out3
);
    // amt counts in units of 0.5 yuan: 0..6 (0.0 .. 3.0 yuan)
    logic [2:0] amt;

    wire dispense = (!sel && (amt >= 3'd3)) || (sel && (amt >= 3'd5));

    always @(posedge clk or negedge rst) begin
        if (!rst) begin
            amt <= 3'd0;
        end else if (dispense) begin
            amt <= 3'd0;
        end else if (d1) begin
            amt <= amt + 3'd1;
        end else if (d2) begin
            amt <= amt + 3'd2;
        end
    end

    always @(*) begin
        if (!rst) begin
            out1 = 1'b0;
            out2 = 1'b0;
            out3 = 1'b0;
        end else if (!sel) begin
            out1 = (amt >= 3'd3);
            out2 = 1'b0;
            out3 = (amt >  3'd3);
        end else begin
            out1 = 1'b0;
            out2 = (amt >= 3'd5);
            out3 = (amt >  3'd5);
        end
    end
endmodule
