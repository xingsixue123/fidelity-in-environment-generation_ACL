module RefModule (
    input  wire        clk,
    input  wire        rst,
    input  wire        we_i,
    input  wire [4:0]  waddr_i,
    input  wire [4:0]  raddr_i,
    input  wire [31:0] data_i,
    input  wire [31:0] excepttype_i,
    input  wire [5:0]  int_i,
    input  wire [31:0] current_inst_addr_i,
    input  wire        is_in_delayslot_i,
    output reg  [31:0] data_o,
    output reg  [31:0] count_o,
    output reg  [31:0] compare_o,
    output reg  [31:0] status_o,
    output reg  [31:0] cause_o,
    output reg  [31:0] epc_o,
    output reg  [31:0] config_o,
    output reg  [31:0] prid_o,
    output reg         timer_int_o
);
    localparam [4:0] CP0_COUNT   = 5'd9;
    localparam [4:0] CP0_COMPARE = 5'd11;
    localparam [4:0] CP0_STATUS  = 5'd12;
    localparam [4:0] CP0_CAUSE   = 5'd13;
    localparam [4:0] CP0_EPC     = 5'd14;
    localparam [4:0] CP0_PRID    = 5'd15;
    localparam [4:0] CP0_CONFIG  = 5'd16;

    always @(*) begin
        if (rst)
            data_o = 32'd0;
        else begin
            case (raddr_i)
                CP0_COUNT:   data_o = count_o;
                CP0_COMPARE: data_o = compare_o;
                CP0_STATUS:  data_o = status_o;
                CP0_CAUSE:   data_o = cause_o;
                CP0_EPC:     data_o = epc_o;
                CP0_PRID:    data_o = prid_o;
                CP0_CONFIG:  data_o = config_o;
                default:     data_o = 32'd0;
            endcase
        end
    end

    always @(posedge clk) begin
        if (rst) begin
            count_o <= 32'd0;
            compare_o <= 32'd0;
            status_o <= 32'h10000000;
            cause_o <= 32'd0;
            epc_o <= 32'd0;
            config_o <= 32'h00008000;
            prid_o <= 32'h004C0102;
            timer_int_o <= 1'b0;
        end else begin
            count_o <= count_o + 32'd1;
            cause_o[15:10] <= int_i;

            if (we_i) begin
                case (waddr_i)
                    CP0_COUNT:   count_o <= data_i;
                    CP0_COMPARE: begin compare_o <= data_i; timer_int_o <= 1'b0; end
                    CP0_STATUS:  status_o <= data_i;
                    CP0_CAUSE: begin
                        cause_o[9:8] <= data_i[9:8];
                        cause_o[22]  <= data_i[22];
                        cause_o[23]  <= data_i[23];
                    end
                    CP0_EPC:     epc_o <= data_i;
                    default: begin end
                endcase
            end

            if (we_i && (waddr_i == CP0_COMPARE))
                timer_int_o <= 1'b0;
            else if ((compare_o != 32'd0) && (count_o == compare_o))
                timer_int_o <= 1'b1;

            case (excepttype_i)
                32'h00000001: begin
                    status_o[1] <= 1'b1;
                    cause_o[6:2] <= 5'd0;
                    if (is_in_delayslot_i) begin
                        cause_o[31] <= 1'b1;
                        epc_o <= current_inst_addr_i - 32'd4;
                    end else begin
                        cause_o[31] <= 1'b0;
                        epc_o <= current_inst_addr_i;
                    end
                end
                32'h00000008, 32'h0000000a, 32'h0000000c, 32'h0000000d: begin
                    status_o[1] <= 1'b1;
                    case (excepttype_i)
                        32'h00000008: cause_o[6:2] <= 5'd8;
                        32'h0000000a: cause_o[6:2] <= 5'd10;
                        32'h0000000c: cause_o[6:2] <= 5'd12;
                        default:      cause_o[6:2] <= 5'd13;
                    endcase
                    if (status_o[1] == 1'b0) begin
                        if (is_in_delayslot_i) begin
                            cause_o[31] <= 1'b1;
                            epc_o <= current_inst_addr_i - 32'd4;
                        end else begin
                            cause_o[31] <= 1'b0;
                            epc_o <= current_inst_addr_i;
                        end
                    end
                end
                32'h0000000e: status_o[1] <= 1'b0;
                default: begin end
            endcase
        end
    end
endmodule
