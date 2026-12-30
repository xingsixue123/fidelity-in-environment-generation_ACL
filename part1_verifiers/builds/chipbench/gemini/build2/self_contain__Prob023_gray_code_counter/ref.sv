module RefModule (
    input            clk,
    input            rst_n,
    output reg [3:0] gray_out
);

    reg        step;
    wire [3:0] bin;
    wire [3:0] bin_next;
    wire [3:0] gray_next;

    assign bin[3] = gray_out[3];
    assign bin[2] = bin[3] ^ gray_out[2];
    assign bin[1] = bin[2] ^ gray_out[1];
    assign bin[0] = bin[1] ^ gray_out[0];

    assign bin_next  = bin + 4'd1;
    assign gray_next = bin_next ^ (bin_next >> 1);

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            step     <= 1'b0;
            gray_out <= 4'b0000;
        end else begin
            step <= ~step;
            if (step)
                gray_out <= gray_next;
        end
    end

endmodule
