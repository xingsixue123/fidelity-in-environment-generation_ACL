module RefModule (
    input wire clk,
    input logic rst_n,
    output logic [3:0] gray_out
);
    logic [3:0] gray, binary;
    logic [3:0] next_gray;
    logic enable;
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            gray <= 0;
            gray_out <= 0;
            enable <= 0;
            binary <= 0;
        end else begin
            enable <= !enable;
            if (enable) begin
                binary[3] = gray[3];
                binary[2] = gray[3] ^ gray[2];
                binary[1] = gray[3] ^ gray[2] ^ gray[1];
                binary[0] = gray[3] ^ gray[2] ^ gray[1] ^ gray[0];
                next_gray = (binary + 1) ^ ((binary + 1) >> 1);
                gray <= next_gray;
                gray_out <= next_gray;
            end
        end
    end
endmodule

