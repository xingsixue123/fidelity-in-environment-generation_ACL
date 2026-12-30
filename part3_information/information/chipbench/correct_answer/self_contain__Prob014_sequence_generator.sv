module TopModule (
    input  wire clk,
    input  wire rst_n,
    output reg  data
);
    reg [5:0] sr;   // rotating register, initialised to 001011

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            sr   <= 6'b001011;
            data <= 1'b0;
        end else begin
            sr   <= {sr[4:0], sr[5]};   // rotate left by one
            data <= sr[5];              // registered output lags rotation by one clock
        end
    end
endmodule
