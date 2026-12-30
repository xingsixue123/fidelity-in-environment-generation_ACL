module TopModule (
    input  wire clk,
    input  wire rst,        // active-low asynchronous reset
    input  wire d1,         // 0.5 yuan level input
    input  wire d2,         // 1 yuan level input
    input  wire sel,        // 0: beverage 1 (1.5 yuan), 1: beverage 2 (2.5 yuan)
    output reg  out1,
    output reg  out2,
    output reg  out3        // 0.5 yuan change
);
    // amount is kept in units of 0.5 yuan
    reg [7:0] amt;

    wire [7:0] price     = sel ? 8'd5 : 8'd3;   // 2.5 yuan or 1.5 yuan
    wire       purchase  = (amt >= price);

    always @(*) begin
        out1 = 1'b0;
        out2 = 1'b0;
        out3 = 1'b0;
        if (rst) begin
            if (!sel && purchase) out1 = 1'b1;
            if ( sel && purchase) out2 = 1'b1;
            if (purchase && (amt > price)) out3 = 1'b1;   // one 0.5 yuan coin of change
        end
    end

    always @(posedge clk or negedge rst) begin
        if (!rst) begin
            amt <= 8'd0;
        end else if (purchase) begin
            amt <= 8'd0;                                   // coins in this cycle are not counted
        end else begin
            amt <= amt + (d1 ? 8'd1 : (d2 ? 8'd2 : 8'd0)); // d1 has priority over d2
        end
    end
endmodule
