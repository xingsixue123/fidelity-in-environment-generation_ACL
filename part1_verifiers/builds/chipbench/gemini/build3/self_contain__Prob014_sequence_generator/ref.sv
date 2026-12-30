module RefModule (
    input  wire clk,
    input  wire rst_n,
    output reg  data
);

    reg [5:0] seq;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            seq  <= 6'b001011;
            data <= 1'b0;
        end else begin
            seq  <= {seq[4:0], seq[5]};
            data <= seq[5];
        end
    end

endmodule
