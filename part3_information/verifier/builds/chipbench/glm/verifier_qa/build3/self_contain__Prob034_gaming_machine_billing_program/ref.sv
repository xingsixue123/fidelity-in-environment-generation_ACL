module RefModule(input clk, rst_n, input logic [9:0] money, set, boost,
    output logic [9:0] remain, output logic yellow, red);
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) remain <= 0;
        else if (set) remain <= remain + money;
        else if (boost && remain >= 2) remain <= remain - 2;
        else if (!boost && remain >= 1) remain <= remain - 1;
    end
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin yellow <= 0; red <= 0; end
        else begin
            yellow <= (remain > 0) && (remain < 10);
            red <= boost ? (remain < 2) : (remain < 1);
        end
    end
endmodule
