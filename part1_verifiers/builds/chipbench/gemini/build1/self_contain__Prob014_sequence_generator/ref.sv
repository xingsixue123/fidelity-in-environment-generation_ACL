module RefModule (
    input  logic clk,
    input  logic rst_n,
    output logic data
);
    logic [5:0] seq;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            seq  <= 6'b001011;
            data <= 1'b0;
        end else begin
            data <= seq[5];
            seq  <= {seq[4:0], seq[5]};
        end
    end
endmodule
