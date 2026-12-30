module RefModule(
    input clk, rst_n, output logic [3:0] gray_out
);
    logic [3:0] gray, binary, next_binary, next_gray;
    logic phase;
    always_comb begin
        binary = {gray[3], gray[3]^gray[2], gray[3]^gray[2]^gray[1], gray[3]^gray[2]^gray[1]^gray[0]};
        next_binary = binary + 1;
        next_gray = next_binary ^ (next_binary >> 1);
    end
    always_ff @(posedge clk or negedge rst_n) begin
        if(!rst_n) begin gray<=0; phase<=0; end
        else begin
            phase <= ~phase;
            if (phase) gray <= next_gray;
        end
    end
    assign gray_out=gray;
endmodule
